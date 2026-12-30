import base64
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import logging
import secrets
from urllib.parse import urlencode

import httpx
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.encryption import decrypt_token, encrypt_token, hash_oauth_state
from app.core.exceptions import (
    DatabaseUnavailableError,
    EmailSendError,
    GmailAuthError,
    GmailConfigError,
    GmailQuotaError,
)
from app.database.models import GmailConnection, OAuthState, User

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

# Minimal scopes: send email + read authorized Google account email address.
GMAIL_OAUTH_SCOPES = (
    "https://www.googleapis.com/auth/gmail.send "
    "openid email"
)
_HTTP_TIMEOUT = 20.0


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def is_google_oauth_configured() -> bool:
    return bool(
        settings.google_client_id
        and settings.google_client_secret
        and settings.google_redirect_uri
        and settings.token_encryption_key
    )


def _require_oauth_config() -> None:
    if not is_google_oauth_configured():
        raise GmailConfigError(
            "Google OAuth is not configured on the server. Set GOOGLE_CLIENT_ID, "
            "GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, and TOKEN_ENCRYPTION_KEY in backend/.env."
        )


def _safe_redirect_path(path: str | None) -> str:
    if not path or not path.startswith("/") or path.startswith("//"):
        return "/dashboard/new"
    return path[:255]


def create_authorization_url(
    db: Session,
    *,
    user: User,
    redirect_path: str = "/dashboard/new",
) -> str:
    """Create a short-lived, single-use OAuth state and return Google's consent URL."""
    _require_oauth_config()
    now = _utcnow()
    raw_state = secrets.token_urlsafe(32)
    state_hash = hash_oauth_state(raw_state)
    expires_at = now + timedelta(seconds=settings.oauth_state_ttl_seconds)

    try:
        # Clean up expired states for this user to prevent table growth.
        db.execute(
            delete(OAuthState).where(
                (OAuthState.user_id == user.id) & (OAuthState.expires_at < now)
            )
        )
        db.add(
            OAuthState(
                state_hash=state_hash,
                user_id=user.id,
                redirect_path=_safe_redirect_path(redirect_path),
                expires_at=expires_at,
                created_at=now,
            )
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error creating OAuth state (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": GMAIL_OAUTH_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": raw_state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def consume_oauth_state(db: Session, *, raw_state: str) -> OAuthState:
    """Validate and atomically delete a single-use, unexpired OAuth state."""
    if not raw_state or not raw_state.strip():
        raise GmailAuthError("Missing OAuth state parameter.", code="invalid_oauth_state")

    state_hash = hash_oauth_state(raw_state.strip())
    try:
        record = db.execute(
            select(OAuthState).where(OAuthState.state_hash == state_hash)
        ).scalar_one_or_none()
        if record is None:
            raise GmailAuthError(
                "OAuth state is invalid or was already used. Please try connecting Gmail again.",
                code="invalid_oauth_state",
            )

        # Single-use: delete immediately before checking expiry.
        db.delete(record)
        db.commit()
    except GmailAuthError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error consuming OAuth state (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc

    if _as_utc(record.expires_at) < _utcnow():
        raise GmailAuthError(
            "OAuth authorization session expired. Please try connecting Gmail again.",
            code="expired_oauth_state",
        )
    return record


def _exchange_code_for_tokens(code: str) -> dict:
    """Exchange Google authorization code for access & refresh tokens."""
    _require_oauth_config()
    try:
        resp = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=_HTTP_TIMEOUT,
        )
    except httpx.TimeoutException as exc:
        logger.warning("Google OAuth token exchange timed out.")
        raise EmailSendError("Google authorization timed out. Please try again.") from exc
    except httpx.RequestError as exc:
        logger.warning("Google OAuth token exchange network error (%s).", type(exc).__name__)
        raise EmailSendError("Could not reach Google authorization servers.") from exc

    if resp.status_code != 200:
        err_code = ""
        try:
            err_code = str(resp.json().get("error", ""))
        except Exception:
            pass
        logger.warning("Google token exchange failed (status=%s, err=%s).", resp.status_code, err_code)
        if err_code == "redirect_uri_mismatch":
            raise GmailConfigError(
                "Google OAuth redirect URI mismatch. Verify GOOGLE_REDIRECT_URI matches Google Cloud Console."
            )
        if err_code == "invalid_client":
            raise GmailConfigError("Invalid Google OAuth client credentials on the server.")
        raise GmailAuthError(
            "Could not complete Google authorization. Please try connecting Gmail again."
        )

    return resp.json()


def _fetch_google_email(access_token: str) -> str:
    """Fetch the authorized Google account email address."""
    try:
        resp = httpx.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=_HTTP_TIMEOUT,
        )
    except httpx.RequestError as exc:
        logger.warning("Failed to fetch Google userinfo (%s).", type(exc).__name__)
        raise EmailSendError("Could not verify the connected Google account email.") from exc

    if resp.status_code != 200:
        raise GmailAuthError("Unable to retrieve the authorized Google email address.")

    email = str(resp.json().get("email") or "").strip().lower()
    if not email:
        raise GmailAuthError("Google did not return an email address for this account.")
    return email


def handle_oauth_callback(
    db: Session,
    *,
    code: str | None,
    state: str | None,
    oauth_error: str | None,
) -> tuple[GmailConnection | None, str, str | None]:
    """Handle Google's OAuth callback safely and return `(connection, redirect_path, error_code)`."""
    if not state:
        return None, "/dashboard/new", "invalid_state"

    try:
        state_record = consume_oauth_state(db, raw_state=state)
    except GmailAuthError:
        return None, "/dashboard/new", "invalid_state"

    redirect_path = _safe_redirect_path(state_record.redirect_path)

    if oauth_error:
        logger.info("Google OAuth callback returned error=%s.", oauth_error)
        return None, redirect_path, "access_denied" if oauth_error == "access_denied" else "oauth_failed"

    if not code or not code.strip():
        return None, redirect_path, "missing_code"

    try:
        tokens = _exchange_code_for_tokens(code.strip())
        access_token = str(tokens.get("access_token") or "")
        refresh_token = str(tokens.get("refresh_token") or "")
        scopes = str(tokens.get("scope") or GMAIL_OAUTH_SCOPES)
        expires_in = tokens.get("expires_in")
        token_type = str(tokens.get("token_type") or "Bearer")

        if not access_token:
            return None, redirect_path, "missing_access_token"

        if "https://www.googleapis.com/auth/gmail.send" not in scopes:
            return None, redirect_path, "missing_gmail_scope"

        google_email = _fetch_google_email(access_token)

        existing = db.execute(
            select(GmailConnection).where(GmailConnection.user_id == state_record.user_id)
        ).scalar_one_or_none()

        # Google may omit refresh_token on repeat consents if already issued;
        # require it for new connections, otherwise keep the existing encrypted token.
        if refresh_token:
            encrypted_rt = encrypt_token(refresh_token)
        elif existing is not None:
            encrypted_rt = existing.encrypted_refresh_token
        else:
            logger.warning("Google OAuth did not return a refresh token for new connection.")
            return None, redirect_path, "missing_refresh_token"

        now = _utcnow()
        metadata = {
            "token_type": token_type,
            "expires_in": expires_in,
            "connected_at": now.isoformat(),
        }

        if existing is None:
            connection = GmailConnection(
                user_id=state_record.user_id,
                google_email=google_email,
                encrypted_refresh_token=encrypted_rt,
                scopes=scopes,
                token_metadata=metadata,
                created_at=now,
                updated_at=now,
            )
            db.add(connection)
        else:
            existing.google_email = google_email
            existing.encrypted_refresh_token = encrypted_rt
            existing.scopes = scopes
            existing.token_metadata = metadata
            existing.updated_at = now
            connection = existing

        db.commit()
        db.refresh(connection)
        return connection, redirect_path, None
    except GmailConfigError:
        db.rollback()
        return None, redirect_path, "server_config_error"
    except GmailAuthError:
        db.rollback()
        return None, redirect_path, "auth_failed"
    except Exception as exc:
        db.rollback()
        logger.warning("Unexpected error during OAuth callback (%s).", type(exc).__name__)
        return None, redirect_path, "oauth_failed"


def get_user_gmail_connection(db: Session, *, user: User) -> GmailConnection | None:
    try:
        return db.execute(
            select(GmailConnection).where(GmailConnection.user_id == user.id)
        ).scalar_one_or_none()
    except SQLAlchemyError as exc:
        logger.warning("Database error loading Gmail connection (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def refresh_access_token(connection: GmailConnection) -> str:
    """Refresh an access token using the user's encrypted refresh token."""
    _require_oauth_config()
    refresh_token = decrypt_token(connection.encrypted_refresh_token)

    try:
        resp = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=_HTTP_TIMEOUT,
        )
    except httpx.TimeoutException as exc:
        raise EmailSendError("Timed out refreshing Gmail authorization. Please try again.") from exc
    except httpx.RequestError as exc:
        logger.warning("Network error refreshing Gmail token (%s).", type(exc).__name__)
        raise EmailSendError("Could not reach Google to refresh Gmail authorization.") from exc

    if resp.status_code != 200:
        err_code = ""
        try:
            err_code = str(resp.json().get("error", ""))
        except Exception:
            pass
        logger.warning("Gmail token refresh failed (status=%s, err=%s).", resp.status_code, err_code)
        if err_code == "invalid_grant":
            raise GmailAuthError(
                "Your Gmail access has expired or been revoked. Please reconnect Gmail."
            )
        if err_code == "invalid_client":
            raise GmailConfigError("Invalid Google OAuth client credentials on the server.")
        raise GmailAuthError("Unable to refresh Gmail access. Please reconnect Gmail.")

    access_token = str(resp.json().get("access_token") or "")
    if not access_token:
        raise GmailAuthError("Google did not return a valid access token.")
    return access_token


def disconnect_gmail(db: Session, *, user: User) -> bool:
    """Best-effort revoke Google token and remove stored Gmail connection."""
    connection = get_user_gmail_connection(db, user=user)
    if connection is None:
        return False

    try:
        refresh_token = decrypt_token(connection.encrypted_refresh_token)
        httpx.post(
            GOOGLE_REVOKE_URL,
            data={"token": refresh_token},
            timeout=10.0,
        )
    except Exception:
        # Even if Google revocation fails (already revoked/offline), always delete local token.
        logger.info("Best-effort Google token revoke skipped or failed.")

    try:
        db.delete(connection)
        db.commit()
        return True
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error disconnecting Gmail (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def _encode_mime_message(
    *,
    sender_email: str,
    recipient_email: str,
    subject: str,
    body: str,
) -> str:
    message = EmailMessage()
    message["From"] = sender_email
    message["To"] = recipient_email
    message["Subject"] = subject
    message.set_content(body)
    return base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")


def send_via_gmail_api(
    db: Session,
    *,
    user: User,
    recipient_email: str,
    subject: str,
    body: str,
) -> dict:
    """Send an email directly through the authenticated user's Gmail API connection."""
    connection = get_user_gmail_connection(db, user=user)
    if connection is None:
        raise GmailAuthError(
            "Gmail is not connected. Click 'Connect Gmail' to authorize sending from your account.",
            code="gmail_not_connected",
        )

    access_token = refresh_access_token(connection)
    raw_message = _encode_mime_message(
        sender_email=connection.google_email,
        recipient_email=recipient_email,
        subject=subject,
        body=body,
    )

    try:
        resp = httpx.post(
            GMAIL_SEND_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={"raw": raw_message},
            timeout=_HTTP_TIMEOUT,
        )
    except httpx.TimeoutException as exc:
        logger.warning("Gmail API send timed out.")
        raise EmailSendError("Sending via Gmail timed out. Please try again.") from exc
    except httpx.RequestError as exc:
        logger.warning("Gmail API send network error (%s).", type(exc).__name__)
        raise EmailSendError("Could not reach the Gmail API. Please try again.") from exc

    if resp.status_code in (200, 202):
        return resp.json() if resp.content else {"status": "sent"}

    logger.warning("Gmail API send failed (status=%s).", resp.status_code)
    if resp.status_code == 401:
        raise GmailAuthError(
            "Gmail authorization expired or was revoked. Please reconnect Gmail."
        )
    if resp.status_code == 403:
        err_text = resp.text.lower()
        if "quota" in err_text or "ratelimit" in err_text or "rate limit" in err_text:
            raise GmailQuotaError()
        raise GmailAuthError(
            "Gmail send permission was denied. Please reconnect Gmail and grant send access."
        )
    if resp.status_code == 429:
        raise GmailQuotaError()

    raise EmailSendError("Gmail API rejected the email request. Please try again.")
