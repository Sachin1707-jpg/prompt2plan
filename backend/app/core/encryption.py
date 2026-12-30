import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings
from app.core.exceptions import GmailConfigError

logger = logging.getLogger(__name__)


def _get_fernet() -> Fernet:
    raw_key = settings.token_encryption_key.strip()
    if not raw_key:
        raise GmailConfigError(
            "TOKEN_ENCRYPTION_KEY is not configured on the server."
        )
    try:
        return Fernet(raw_key.encode("utf-8"))
    except Exception as exc:
        logger.warning("Invalid TOKEN_ENCRYPTION_KEY format (%s).", type(exc).__name__)
        raise GmailConfigError(
            "TOKEN_ENCRYPTION_KEY is invalid on the server."
        ) from exc


def encrypt_token(plaintext: str) -> str:
    """Encrypt an OAuth token using Fernet symmetric encryption."""
    if not plaintext:
        raise ValueError("Cannot encrypt an empty token.")
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext: str) -> str:
    """Decrypt a previously encrypted OAuth token."""
    if not ciphertext:
        raise ValueError("Cannot decrypt an empty token.")
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        logger.warning("Failed to decrypt stored OAuth token.")
        raise GmailConfigError(
            "Stored Gmail authorization could not be decrypted. Please reconnect Gmail."
        ) from exc


def hash_oauth_state(state: str) -> str:
    """Return a SHA-256 hex digest of an OAuth state token for safe storage."""
    return hashlib.sha256(state.encode("utf-8")).hexdigest()


def generate_fernet_key() -> str:
    """Helper to generate a valid Fernet key string."""
    return Fernet.generate_key().decode("utf-8")


def is_valid_fernet_key(key: str) -> bool:
    try:
        raw = base64.urlsafe_b64decode(key.encode("utf-8"))
        return len(raw) == 32
    except Exception:
        return False
