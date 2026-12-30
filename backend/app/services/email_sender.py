from email.message import EmailMessage
import logging
import smtplib
import ssl

from app.config import settings
from app.core.exceptions import (
    EmailProviderNotConfiguredError,
    EmailSendError,
)

logger = logging.getLogger(__name__)


def is_email_provider_configured() -> bool:
    """Return True only when backend SMTP credentials and sender address are set."""
    return bool(
        settings.smtp_host
        and settings.smtp_port > 0
        and settings.smtp_from_email
        and (
            (settings.smtp_user and settings.smtp_password)
            or (not settings.smtp_user and not settings.smtp_password)
        )
    )


def send_email_message(
    *,
    recipient_email: str,
    subject: str,
    body: str,
    reply_to: str | None = None,
) -> None:
    """Deliver a plain-text clarification email via configured SMTP server.

    Never claims success if no provider is configured and never leaks credentials.
    """
    if not is_email_provider_configured():
        raise EmailProviderNotConfiguredError()

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = recipient_email
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)

    timeout = 20
    context = ssl.create_default_context()

    try:
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=timeout,
                context=context,
            ) as server:
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=timeout,
            ) as server:
                if settings.smtp_use_tls:
                    server.starttls(context=context)
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
    except smtplib.SMTPAuthenticationError as exc:
        logger.warning("SMTP authentication failed.")
        raise EmailSendError(
            "Email provider authentication failed. Check server SMTP credentials."
        ) from exc
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        logger.warning("SMTP send failed (%s).", type(exc).__name__)
        raise EmailSendError(
            "Unable to deliver the email right now. Please verify email settings and try again."
        ) from exc
