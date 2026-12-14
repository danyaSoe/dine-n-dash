import base64
import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.storage import (
    create_account,
    create_session,
    get_password_hash,
    get_session_email,
    hash_password,
    initialize_storage,
    verify_password,
)

client = TestClient(app)
VALID_CREDENTIALS = {
    "email": "student@example.com",
    "password": "LongEnoughPassword123",
}


@pytest.fixture(autouse=True)
def isolated_storage(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("USER_DB_PATH", str(tmp_path / "users.sqlite3"))
    client.cookies.clear()


def test_registration_creates_account_and_cookie_session() -> None:
    response = client.post("/auth/register", json=VALID_CREDENTIALS)

    assert response.status_code == 201
    assert response.json() == {"email": VALID_CREDENTIALS["email"], "role": "user"}
    assert "dnd_session=" in response.headers["set-cookie"]
    assert "httponly" in response.headers["set-cookie"].lower()


def test_duplicate_email_is_rejected() -> None:
    client.post("/auth/register", json=VALID_CREDENTIALS)
    response = client.post("/auth/register", json=VALID_CREDENTIALS)

    assert response.status_code == 409


def test_login_and_session_logout() -> None:
    client.post("/auth/register", json=VALID_CREDENTIALS)
    client.cookies.clear()

    login = client.post("/auth/session", json=VALID_CREDENTIALS)
    assert login.status_code == 200
    assert login.json() == {"email": VALID_CREDENTIALS["email"], "role": "user"}
    assert client.get("/auth/me").json() == login.json()

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_wrong_password_is_rejected() -> None:
    client.post("/auth/register", json=VALID_CREDENTIALS)
    client.cookies.clear()
    response = client.post(
        "/auth/session",
        json={"email": VALID_CREDENTIALS["email"], "password": "WrongPassword123"},
    )

    assert response.status_code == 401


def test_login_migrates_legacy_pbkdf2_password_hash() -> None:
    password = "LegacyPassword123"
    salt_text = base64.b64encode(b"legacy-account-salt").decode("ascii")
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_text.encode("ascii"),
        600_000,
    )
    legacy_hash = (
        f"pbkdf2_sha256$600000${salt_text}$"
        f"{base64.urlsafe_b64encode(digest).decode('ascii')}"
    )
    assert create_account("legacy@example.com", legacy_hash)

    response = client.post(
        "/auth/session",
        json={"email": "legacy@example.com", "password": password},
    )

    assert response.status_code == 200
    migrated_hash = get_password_hash("legacy@example.com")
    assert migrated_hash is not None
    assert ":" in migrated_hash
    assert not migrated_hash.startswith("pbkdf2_sha256$")


def test_legacy_pbkdf2_hash_accepts_decoded_base64_salt() -> None:
    password = "LegacyPassword123"
    salt = b"legacy-account-salt"
    salt_text = base64.b64encode(salt).decode("ascii")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)
    stored_hash = (
        f"pbkdf2_sha256$600000${salt_text}$"
        f"{base64.urlsafe_b64encode(digest).decode('ascii')}"
    )

    assert verify_password(password, stored_hash)
    assert not verify_password("WrongPassword123", stored_hash)


def test_malformed_stored_password_hash_is_rejected_without_server_error() -> None:
    assert create_account("malformed@example.com", "pbkdf2_sha256$invalid")

    response = client.post(
        "/auth/session",
        json={
            "email": "malformed@example.com",
            "password": "LongEnoughPassword123",
        },
    )

    assert response.status_code == 401


def test_initialize_storage_migrates_legacy_auth_tables(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    database_path = tmp_path / "legacy-users.sqlite3"
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE users (
            email TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        );
        CREATE TABLE sessions (
            jti TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            revoked_at INTEGER
        );
        INSERT INTO users(email, password_hash)
        VALUES ('existing@example.com', 'legacy-hash');
        INSERT INTO sessions(jti, email, expires_at)
        VALUES ('legacy-session', 'existing@example.com', 0);
        """
    )
    connection.close()
    monkeypatch.setenv("USER_DB_PATH", str(database_path))

    initialize_storage()

    assert get_password_hash("existing@example.com") == "legacy-hash"
    assert create_account("new@example.com", hash_password("LongEnoughPassword123"))
    assert get_session_email("current-session-hash") is None

    create_session("existing@example.com", "current-session-hash", 3600)
    assert get_session_email("current-session-hash") == "existing@example.com"

    connection = sqlite3.connect(database_path)
    user_columns = {
        row[1] for row in connection.execute("PRAGMA table_info(users)")
    }
    session_columns = {
        row[1] for row in connection.execute("PRAGMA table_info(sessions)")
    }
    connection.close()
    assert "created_at" in user_columns
    assert session_columns == {"token_hash", "email", "expires_at"}


def test_register_rejects_invalid_email() -> None:
    response = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "LongEnoughPassword123"},
    )

    assert response.status_code == 422


def test_login_rejects_invalid_email() -> None:
    response = client.post(
        "/auth/session",
        json={"email": "not-an-email", "password": "LongEnoughPassword123"},
    )

    assert response.status_code == 422


def test_short_password_is_rejected_without_echoing_secret() -> None:
    password = "tiny-secret"
    response = client.post(
        "/auth/register",
        json={"email": "student@example.com", "password": password},
    )

    assert response.status_code == 422
    assert password not in response.text


def test_missing_credentials_are_rejected_without_echoing_password() -> None:
    password = "LongEnoughPassword123"
    response = client.post("/auth/register", json={"password": password})

    assert response.status_code == 422
    assert password not in response.text


def test_health_check_remains_available() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "user-service"}
