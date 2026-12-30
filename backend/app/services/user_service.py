from datetime import datetime, timezone
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import DatabaseUnavailableError
from app.database.models import User

logger = logging.getLogger(__name__)


def sync_firebase_user(
    db: Session,
    *,
    firebase_uid: str,
    email: str | None = None,
    name: str | None = None,
    profile_picture: str | None = None,
) -> User:
    """Create or update a local User row keyed by verified `firebase_uid`."""
    try:
        user = db.execute(
            select(User).where(User.firebase_uid == firebase_uid)
        ).scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if user is None:
            fallback_name = name or (email.split("@")[0] if email else None)
            user = User(
                firebase_uid=firebase_uid,
                email=email,
                name=fallback_name,
                profile_picture=profile_picture,
                created_at=now,
                updated_at=now,
            )
            db.add(user)
            try:
                db.commit()
            except IntegrityError:
                # Handle concurrent first-request insert race cleanly.
                db.rollback()
                user = db.execute(
                    select(User).where(User.firebase_uid == firebase_uid)
                ).scalar_one()
                return user
            db.refresh(user)
            return user

        changed = False
        if email is not None and email != user.email:
            user.email = email
            changed = True
        if name is not None and name != user.name:
            user.name = name
            changed = True
        if profile_picture is not None and profile_picture != user.profile_picture:
            user.profile_picture = profile_picture
            changed = True

        if changed:
            user.updated_at = now
            db.commit()
            db.refresh(user)

        return user
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error syncing user (%s).", type(exc).__name__)
        raise DatabaseUnavailableError() from exc
