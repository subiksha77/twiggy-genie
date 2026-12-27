"""
Pytest configuration and shared fixtures.
Uses an in-memory SQLite database so tests never touch the real DB.
"""
import sys
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Put backend on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database import Base, get_db
from app.main import app

TEST_DB_URL = "sqlite:///:memory:"

@pytest.fixture(scope="session")
def engine():
    _engine = create_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=_engine)
    yield _engine
    _engine.dispose()

@pytest.fixture(scope="function")
def db(engine):
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    yield session
    session.rollback()
    session.close()

@pytest.fixture(scope="session")
def test_client():
    """Keep a single TestClient lifespan active so MCP v2 session_manager starts once."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="function")
def client(test_client, db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def registered_user(client):
    """Create and authenticate a test user, return headers."""
    res = client.post("/api/auth/register", json={
        "name": "Test User",
        "email": f"test_{os.urandom(4).hex()}@example.com",
        "password": "testpass123",
        "city": "Bengaluru",
        "diet": "nonveg",
        "allergens": [],
        "default_budget": 1000.0,
    })
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def veg_user_headers(client):
    """Vegetarian user with peanut allergy."""
    res = client.post("/api/auth/register", json={
        "name": "Veg User",
        "email": f"veg_{os.urandom(4).hex()}@example.com",
        "password": "vegpass123",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanut"],
        "default_budget": 500.0,
    })
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def jain_user_headers(client):
    """Jain user."""
    res = client.post("/api/auth/register", json={
        "name": "Jain User",
        "email": f"jain_{os.urandom(4).hex()}@example.com",
        "password": "jainpass123",
        "city": "Mumbai",
        "diet": "jain",
        "allergens": [],
        "default_budget": 600.0,
    })
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
