import asyncio
import os

from dotenv import load_dotenv

load_dotenv()

# Point the whole app at the test database BEFORE anything imports it,
# so no test can ever touch student_db.
TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]
assert TEST_DATABASE_URL.rsplit("/", 1)[-1].endswith("_test_db"), (
    "TEST_DATABASE_URL must point at a database whose name ends in _test_db"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["CORS_ORIGINS"] = "http://localhost:5500"
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-real-use")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app import notifications, service, storage  # noqa: E402
from app.database import ASYNC_DATABASE_URL, Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "password123"

# NullPool keeps no connection between requests. TestClient runs each request on
# its own event loop, and a pooled connection cannot move from one loop to another.
engine = create_async_engine(ASYNC_DATABASE_URL, poolclass=NullPool)
TestSession = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as db:
        yield db


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    async def create():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(create())


@pytest.fixture(autouse=True)
def empty_tables():
    yield  # the test runs here; the tables are emptied after it
    async def wipe():
        async with engine.begin() as conn:
            await conn.execute(
                text("TRUNCATE student_files, students, users RESTART IDENTITY CASCADE")
            )

    asyncio.run(wipe())


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    """Every test saves files in its own temporary folder, never in uploads/."""
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    return tmp_path


@pytest.fixture(autouse=True)
def sent_emails(monkeypatch):
    """No test waits two seconds for the fake mail server. The list shows what was sent."""
    sent = []

    async def fake_send(email: str) -> None:
        sent.append(email)

    monkeypatch.setattr(notifications, "send_welcome_email", fake_send)
    return sent


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_user(email: str, role: str) -> None:
    async def create():
        async with TestSession() as db:
            await service.create_user(db, email, PASSWORD, role=role)

    asyncio.run(create())


def login(client: TestClient, email: str) -> dict:
    response = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def headers_for(client: TestClient, role: str) -> dict:
    """Create a user with this role, log in, and return the Authorization header."""
    email = f"{role}@school.test"
    make_user(email, role)
    return login(client, email)


ANNA = {"name": "Anna Khan", "email": "anna@school.test", "age": 14, "phone": "01700000001"}


def add_student(client: TestClient, admin: dict, **overrides) -> dict:
    """Create a student as the admin and return it. Change any field with a keyword."""
    response = client.post("/students", json={**ANNA, **overrides}, headers=admin)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def admin(client):
    return headers_for(client, "admin")


@pytest.fixture
def teacher(client):
    return headers_for(client, "teacher")


@pytest.fixture
def viewer(client):
    return headers_for(client, "viewer")


@pytest.fixture
def png():
    return b"\x89PNG\r\n\x1a\n" + b"0" * 64  # starts like a real PNG, which is all the API checks
