import pytest
from fastapi.testclient import TestClient

from app.main import app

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
