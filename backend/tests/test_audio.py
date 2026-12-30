from io import BytesIO
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.core.exceptions import AIRateLimitError, AITimeoutError
from app.core.firebase_auth import get_current_user
from app.database.models import Base, Message, User
from app.database.session import get_db
from app.main import app
from app.services import audio_service

# Minimal valid magic-byte headers for each supported container format.
VALID_HEADERS: dict[str, tuple[bytes, str]] = {
    ".mp3": (b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 64, "audio/mpeg"),
    ".wav": (b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64, "audio/wav"),
    ".m4a": (b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 64, "audio/m4a"),
    ".mp4": (b"\x00\x00\x00\x18ftypisom" + b"\x00" * 64, "audio/mp4"),
    ".webm": (b"\x1a\x45\xdf\xa3" + b"\x00" * 64, "audio/webm"),
    ".ogg": (b"OggS\x00\x02" + b"\x00" * 64, "audio/ogg"),
    ".flac": (b"fLaC\x00\x00\x00\x22" + b"\x00" * 64, "audio/flac"),
}

SAMPLE_ANALYSIS_JSON = json.dumps(
    {
        "summary": {
            "title": "Shopping Website",
            "project_type": "E-Commerce",
            "overview": "E-commerce site with login, products, cart, payments, and admin panel.",
            "readiness": "needs_clarification",
        },
        "requirements": [
            {
                "id": "req-001",
                "text": "User login",
                "category": "Authentication",
                "status": "confirmed",
                "evidence": "login",
                "reason": "Explicitly requested.",
            },
            {
                "id": "req-002",
                "text": "Payment provider selection",
                "category": "Payments",
                "status": "missing",
                "evidence": None,
                "reason": "No payment provider was specified.",
            },
        ],
        "vague_terms": [],
        "deliverables": ["E-commerce website", "Admin panel"],
        "responsibilities": {"client": [], "team": []},
        "constraints": [],
        "questions": [
            {
                "id": "q-001",
                "question": "Which payment gateway should be integrated?",
                "priority": "high",
                "category": "Payments",
                "reason": "Required to scope checkout.",
            }
        ],
        "checklist": [],
        "scope_risks": [],
    }
)


def _setup_audio_env():
    audio_service._rate_buckets.clear()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    db = TestingSession()
    alice = User(firebase_uid="uid-a", email="alice@example.com", name="Alice")
    bob = User(firebase_uid="uid-b", email="bob@example.com", name="Bob")
    db.add_all([alice, bob])
    db.commit()
    db.refresh(alice)
    db.refresh(bob)
    active_user = [alice]

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    def override_user():
        return active_user[0]

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    client = TestClient(app)
    return {
        "engine": engine,
        "db": db,
        "alice": alice,
        "bob": bob,
        "active_user": active_user,
        "client": client,
    }


def _teardown(env: dict) -> None:
    app.dependency_overrides.clear()
    env["db"].close()
    env["engine"].dispose()
    audio_service._rate_buckets.clear()


def test_audio_endpoints_require_authentication() -> None:
    app.dependency_overrides.clear()
    client = TestClient(app)
    resp = client.post(
        "/api/audio/transcribe",
        files={"file": ("call.mp3", VALID_HEADERS[".mp3"][0], "audio/mpeg")},
    )
    assert resp.status_code == 401
    clean = client.post("/api/audio/clean-request", json={"transcript": "hello"})
    assert clean.status_code == 401


@pytest.mark.parametrize("ext", list(VALID_HEADERS.keys()))
def test_supported_audio_formats_accepted_and_temp_files_cleaned(ext: str) -> None:
    env = _setup_audio_env()
    data, mime = VALID_HEADERS[ext]
    captured_paths: list[Path] = []

    def _fake_audio_call(**kwargs):
        captured_paths.append(Path(kwargs["file_path"]))
        assert Path(kwargs["file_path"]).exists()
        return json.dumps(
            {
                "transcript": "Client bol raha tha ki login aur payment chahiye.",
                "detected_language": "Hinglish",
                "duration_seconds": 12.5,
                "speech_detected": True,
                "quality_notes": None,
            }
        )

    fake_client = MagicMock()
    fake_client.model = "gemini-3.5-flash-lite"
    fake_client.generate_structured_json_with_audio.side_effect = _fake_audio_call

    try:
        with patch("app.services.audio_service.GeminiClient", return_value=fake_client):
            resp = env["client"].post(
                "/api/audio/transcribe",
                files={"file": (f"recording{ext}", BytesIO(data), mime)},
                data={"language": "auto"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "completed"
        assert body["detected_language"] == "Hinglish"
        assert body["model"] == "gemini-3.5-flash-lite"
        assert body["transfer_mode"] == "inline"
        assert len(captured_paths) == 1
        # Temp file MUST be deleted after processing
        assert not captured_paths[0].exists()
    finally:
        _teardown(env)


def test_audio_validation_rejects_unsupported_empty_corrupt_and_oversized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _setup_audio_env()
    try:
        # Unsupported extension
        r_ext = env["client"].post(
            "/api/audio/transcribe",
            files={"file": ("malware.exe", b"MZ\x90\x00" * 10, "application/octet-stream")},
        )
        assert r_ext.status_code == 400

        # Empty file
        r_empty = env["client"].post(
            "/api/audio/transcribe",
            files={"file": ("empty.mp3", b"", "audio/mpeg")},
        )
        assert r_empty.status_code == 400

        # Corrupt / mismatched magic bytes (text renamed to .mp3)
        r_corrupt = env["client"].post(
            "/api/audio/transcribe",
            files={"file": ("fake.mp3", b"this is not real mp3 audio bytes", "audio/mpeg")},
        )
        assert r_corrupt.status_code == 400

        # Oversized file (> configured limit)
        monkeypatch.setattr(settings, "audio_max_file_size_mb", 1)
        oversized = VALID_HEADERS[".wav"][0] + (b"\x00" * (1024 * 1024 + 512))
        r_big = env["client"].post(
            "/api/audio/transcribe",
            files={"file": ("huge.wav", BytesIO(oversized), "audio/wav")},
        )
        assert r_big.status_code == 413
    finally:
        _teardown(env)


def test_audio_large_file_uses_files_api_and_handles_no_speech_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = _setup_audio_env()
    monkeypatch.setattr(settings, "audio_inline_threshold_mb", 1)
    monkeypatch.setattr(settings, "audio_max_file_size_mb", 5)

    big_valid = VALID_HEADERS[".mp3"][0] + (b"\x00" * (1024 * 1024 + 1024))
    fake_client = MagicMock()
    fake_client.model = "gemini-3.5-flash-lite"
    fake_client.generate_structured_json_with_audio.return_value = json.dumps(
        {
            "transcript": "",
            "detected_language": None,
            "duration_seconds": 5.0,
            "speech_detected": False,
            "quality_notes": "Only silence detected.",
        }
    )

    try:
        with patch("app.services.audio_service.GeminiClient", return_value=fake_client):
            r_no_speech = env["client"].post(
                "/api/audio/transcribe",
                files={"file": ("silent.mp3", BytesIO(big_valid), "audio/mpeg")},
            )
        assert r_no_speech.status_code == 200
        assert r_no_speech.json()["status"] == "no_speech"
        assert r_no_speech.json()["transfer_mode"] == "files_api"
        assert fake_client.generate_structured_json_with_audio.call_args.kwargs["use_files_api"] is True

        # Gemini timeout -> 504
        fake_client.generate_structured_json_with_audio.side_effect = AITimeoutError("timed out")
        with patch("app.services.audio_service.GeminiClient", return_value=fake_client):
            assert (
                env["client"].post(
                    "/api/audio/transcribe",
                    files={"file": ("a.mp3", BytesIO(VALID_HEADERS[".mp3"][0]), "audio/mpeg")},
                ).status_code
                == 504
            )

        # Gemini rate limit -> 429
        fake_client.generate_structured_json_with_audio.side_effect = AIRateLimitError("quota")
        with patch("app.services.audio_service.GeminiClient", return_value=fake_client):
            assert (
                env["client"].post(
                    "/api/audio/transcribe",
                    files={"file": ("a.mp3", BytesIO(VALID_HEADERS[".mp3"][0]), "audio/mpeg")},
                ).status_code
                == 429
            )
    finally:
        _teardown(env)


def test_clean_request_and_unified_analysis_pipeline_with_provenance_and_isolation() -> None:
    env = _setup_audio_env()
    fake_ai = MagicMock()
    fake_ai.model = "gemini-3.5-flash-lite"

    clean_text = (
        "The client wants an e-commerce website with login, product listings, "
        "cart, payment integration, and an admin panel. Delivery timeline is not finalized."
    )

    try:
        # Step 1: Convert approved Hinglish transcript into clean project request
        fake_ai.generate_structured_json.return_value = json.dumps(
            {"clean_project_request": clean_text}
        )
        with patch("app.services.audio_service.GeminiClient", return_value=fake_ai):
            clean_resp = env["client"].post(
                "/api/audio/clean-request",
                json={
                    "transcript": "Client bol raha tha ki shopping website chahiye login aur payment ke saath.",
                    "language": "Hinglish",
                },
            )
        assert clean_resp.status_code == 200
        assert clean_resp.json()["clean_project_request"] == clean_text

        # Step 2: Analyze audio-derived request & text request using the SAME pipeline
        fake_ai.generate_structured_json.return_value = SAMPLE_ANALYSIS_JSON
        with patch("app.ai.analyzer.GeminiClient", return_value=fake_ai):
            audio_analysis_resp = env["client"].post(
                "/api/analyze",
                json={
                    "project_request": clean_text,
                    "input_source": "audio",
                    "audio_metadata": {
                        "original_transcript": "Client bol raha tha ki login chahiye.",
                        "edited_transcript": "Client bol raha tha ki login aur payment chahiye.",
                        "approved_project_request": clean_text,
                        "transcription_model": "gemini-3.5-flash-lite",
                        "detected_language": "Hinglish",
                        "audio_filename": "client-call.mp3",
                    },
                },
            )
            text_analysis_resp = env["client"].post(
                "/api/analyze",
                json={"project_request": clean_text},
            )

        assert audio_analysis_resp.status_code == 200
        assert text_analysis_resp.status_code == 200
        audio_body = audio_analysis_resp.json()
        text_body = text_analysis_resp.json()
        # Same structured response keys & classification pipeline
        assert set(audio_body.keys()) == set(text_body.keys())
        assert audio_body["completeness"]["score"] == text_body["completeness"]["score"]
        assert len(audio_body["requirements"]) == len(text_body["requirements"])

        # Provenance persisted cleanly in DB (no raw audio bytes stored)
        user_msg = env["db"].execute(
            select(Message).where(
                Message.conversation_id == __import__("uuid").UUID(audio_body["conversation_id"]),
                Message.role == "user",
            )
        ).scalar_one()
        assert user_msg.input_source == "audio"
        assert user_msg.message_metadata["transcription_model"] == "gemini-3.5-flash-lite"
        assert user_msg.message_metadata["detected_language"] == "Hinglish"

        # Ownership isolation: Bob cannot continue Alice's audio conversation
        env["active_user"][0] = env["bob"]
        assert (
            env["client"].post(
                "/api/analyze",
                json={
                    "project_request": "Unauthorized follow-up",
                    "conversation_id": audio_body["conversation_id"],
                },
            ).status_code
            == 404
        )
    finally:
        _teardown(env)
