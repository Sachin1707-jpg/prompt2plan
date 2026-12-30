from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.firebase_auth import get_current_user
from app.database.models import Base, User
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def auth_db_override() -> Generator[User, None, None]:
    """Provide an isolated in-memory SQLite DB and verified mock user for route tests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    seed_db = TestingSession()
    test_user = User(
        firebase_uid="test-firebase-uid",
        email="tester@example.com",
        name="Test User",
        profile_picture=None,
    )
    seed_db.add(test_user)
    seed_db.commit()
    seed_db.refresh(test_user)
    seed_db.close()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    def override_get_current_user() -> User:
        return test_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    try:
        yield test_user
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
