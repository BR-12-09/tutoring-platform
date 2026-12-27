"""One in-memory SQLite connection per test. Never drop tables in the app database."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import BaseSQL, get_db
from app.services.auth import hash_password
from app.models.user import User, UserRole


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    BaseSQL.metadata.create_all(bind=engine)
    factory = sessionmaker(autoflush=False, bind=engine)
    try:
        with factory() as session:
            yield session
    finally:
        engine.dispose()


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    # Keep lifespan disabled here. Startup normally initializes PostgreSQL.
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.pop(get_db, None)


def create_user(db, first, role):
    user = User(first_name=first, last_name=role.value.title(), role=role,
                email=f"{first.lower()}.{role.value}@example.com",
                hashed_password=hash_password("pass"))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def tutor_user(db_session):
    return create_user(db_session, "Alice", UserRole.tutor)


@pytest.fixture
def student_user(db_session):
    return create_user(db_session, "Bob", UserRole.student)
