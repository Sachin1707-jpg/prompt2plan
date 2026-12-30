from dataclasses import dataclass
import logging
import os

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from fastapi import Depends, Header
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import AuthUnauthorizedError, AuthUnavailableError
from app.database.models import User
from app.database.session import get_db
from app.services.user_service import sync_firebase_user

logger = logging.getLogger(__name__)

_firebase_app: firebase_admin.App | None = None
_google_request: google_requests.Request | None = None


@dataclass(frozen=True)
class VerifiedFirebaseToken:
    """Verified identity claims extracted strictly from verified Firebase JWT."""

    uid: str
    email: str | None
    name: str | None
    picture: str | None


def _get_project_id() -> str:
    return (
        settings.firebase_project_id
        or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    )


def _get_firebase_app() -> firebase_admin.App:
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    if firebase_admin._apps:
        _firebase_app = firebase_admin.get_app()
        return _firebase_app

    project_id = _get_project_id()
    cred_path = settings.google_application_credentials

    if cred_path:
        cred = credentials.Certificate(cred_path)
        options = {"projectId": project_id} if project_id else None
        _firebase_app = firebase_admin.initialize_app(cred, options=options)
        return _firebase_app

    if not project_id:
        raise AuthUnavailableError(
            "FIREBASE_PROJECT_ID is not configured on the server."
        )

    _firebase_app = firebase_admin.initialize_app(options={"projectId": project_id})
    return _firebase_app


def _get_google_request() -> google_requests.Request:
    global _google_request
    if _google_request is None:
        _google_request = google_requests.Request()
    return _google_request


def verify_firebase_id_token(id_token: str) -> VerifiedFirebaseToken:
    """Verify a Firebase ID token and return trusted identity claims.

    - When `GOOGLE_APPLICATION_CREDENTIALS` is configured, verifies via
      Firebase Admin SDK (`firebase_admin.auth.verify_id_token`).
    - Otherwise, cryptographically verifies the RS256 Firebase JWT against
      Google's official public certificates using `google.oauth2.id_token`
      and strict `audience`/`issuer` validation against `FIREBASE_PROJECT_ID`.
    """
    project_id = _get_project_id()
    use_admin_sdk = bool(settings.google_application_credentials)

    if not use_admin_sdk and not project_id:
        raise AuthUnavailableError(
            "FIREBASE_PROJECT_ID is not configured on the server."
        )

    try:
        if use_admin_sdk:
            app = _get_firebase_app()
            decoded = firebase_auth.verify_id_token(
                id_token,
                app=app,
                check_revoked=False,
            )
        else:
            decoded = google_id_token.verify_firebase_token(
                id_token,
                _get_google_request(),
                audience=project_id,
                clock_skew_in_seconds=5,
            )
    except firebase_auth.ExpiredIdTokenError as exc:
        raise AuthUnauthorizedError(
            "Your session has expired. Please sign in again."
        ) from exc
    except firebase_auth.RevokedIdTokenError as exc:
        raise AuthUnauthorizedError(
            "Your session was revoked. Please sign in again."
        ) from exc
    except firebase_auth.InvalidIdTokenError as exc:
        raise AuthUnauthorizedError("Invalid Firebase authentication token.") from exc
    except ValueError as exc:
        msg = str(exc).lower()
        if "expired" in msg:
            raise AuthUnauthorizedError(
                "Your session has expired. Please sign in again."
            ) from exc
        raise AuthUnauthorizedError("Invalid Firebase authentication token.") from exc
    except Exception as exc:
        logger.warning("Firebase token verification error (%s).", type(exc).__name__)
        raise AuthUnauthorizedError("Unable to verify authentication token.") from exc

    uid = decoded.get("user_id") or decoded.get("uid") or decoded.get("sub")
    if not uid or not isinstance(uid, str):
        raise AuthUnauthorizedError("Authentication token is missing user identifier.")

    email = decoded.get("email")
    name = decoded.get("name")
    picture = decoded.get("picture")
    return VerifiedFirebaseToken(
        uid=uid,
        email=str(email) if email else None,
        name=str(name) if name else None,
        picture=str(picture) if picture else None,
    )


def get_verified_token(
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> VerifiedFirebaseToken:
    """Extract and verify the Bearer Firebase ID token from Authorization header."""
    if not authorization:
        raise AuthUnauthorizedError("Missing Authorization Bearer token.")

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AuthUnauthorizedError(
            "Authorization header must use Bearer <token> format."
        )

    return verify_firebase_id_token(parts[1].strip())


def get_current_user(
    token: VerifiedFirebaseToken = Depends(get_verified_token),
    db: Session = Depends(get_db),
) -> User:
    """Verify Firebase token and return the synchronized PostgreSQL User record."""
    return sync_firebase_user(
        db,
        firebase_uid=token.uid,
        email=token.email,
        name=token.name,
        profile_picture=token.picture,
    )
