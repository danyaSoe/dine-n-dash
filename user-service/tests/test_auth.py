import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from app import auth
from app.main import SESSION_COOKIE_NAME, SESSION_COOKIE_PATH, app

VALID_CREDENTIALS = {"email": "student@example.com", "password": "LongEnoughPassword123"}


@pytest.fixture
def client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-that-is-long-enough-123456")
    monkeypatch.setenv("AUTH_DATABASE_PATH", str(tmp_path / "users.sqlite3"))
    monkeypatch.setenv("JWT_ACCESS_TOKEN_TTL_MINUTES", "15")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    with TestClient(app) as test_client:
        yield test_client


def test_register_creates_user_and_browser_session(client: TestClient) -> None:
    response = client.post("/auth/register", json=VALID_CREDENTIALS)
    cookie = client.cookies.get(SESSION_COOKIE_NAME)

    assert response.status_code == 201
    assert response.json() == {"email": VALID_CREDENTIALS["email"], "role": "user"}
    assert cookie
    current_user = client.get(
        "/auth/me",
        headers={"Cookie": f"{SESSION_COOKIE_NAME}={cookie}"},
    )
    assert current_user.json() == response.json()

    with sqlite3.connect(auth._database_path()) as connection:
        password_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?",
            (VALID_CREDENTIALS["email"],),
        ).fetchone()[0]
    assert VALID_CREDENTIALS["password"] not in password_hash


def test_register_rejects_duplicate_email(client: TestClient) -> None:
    client.post("/auth/register", json=VALID_CREDENTIALS)

    response = client.post("/auth/register", json=VALID_CREDENTIALS)

    assert response.status_code == 409
    assert response.json() == {"detail": "Akun dengan email tersebut sudah terdaftar."}


def test_login_rejects_unprovisioned_user(client: TestClient) -> None:
    response = client.post("/auth/login", json=VALID_CREDENTIALS)

    assert response.status_code == 401
    assert response.json() == {"detail": "Email atau password tidak valid."}


def test_register_rejects_invalid_email(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "LongEnoughPassword123"},
    )

    assert response.status_code == 422


def test_login_rejects_invalid_email(client: TestClient) -> None:
    response = client.post(
        "/auth/login",
        json={"email": "not-an-email", "password": "LongEnoughPassword123"},
    )

    assert response.status_code == 422


def test_register_rejects_short_password_without_echoing_it(
    client: TestClient,
) -> None:
    password = "tiny-secret"
    response = client.post(
        "/auth/register",
        json={"email": "student@example.com", "password": password},
    )

    assert response.status_code == 422
    assert password not in response.text


def test_login_rejects_short_password_without_echoing_it(
    client: TestClient,
) -> None:
    password = "tiny-secret"
    response = client.post(
        "/auth/login",
        json={"email": "student@example.com", "password": password},
    )

    assert response.status_code == 422
    assert password not in response.text


def test_login_rejects_empty_or_missing_credentials(client: TestClient) -> None:
    empty_response = client.post(
        "/auth/login",
        json={"email": "", "password": ""},
    )
    missing_response = client.post(
        "/auth/login",
        json={"email": "student@example.com"},
    )

    assert empty_response.status_code == 422
    assert missing_response.status_code == 422


def test_missing_credentials_are_rejected_without_echoing_password(
    client: TestClient,
) -> None:
    password = "LongEnoughPassword123"
    response = client.post(
        "/auth/register",
        json={"password": password},
    )

    assert response.status_code == 422
    assert password not in response.text


def test_authentication_openapi_reports_login_and_register(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    assert "201" in schema["paths"]["/auth/register"]["post"]["responses"]
    assert "409" in schema["paths"]["/auth/register"]["post"]["responses"]
    assert "200" in schema["paths"]["/auth/login"]["post"]["responses"]


def test_login_issues_token_for_valid_credentials(client: TestClient) -> None:
    auth.create_user(**VALID_CREDENTIALS)

    response = client.post("/auth/login", json=VALID_CREDENTIALS)

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] == 900
    assert payload["user"] == {"email": VALID_CREDENTIALS["email"], "role": "user"}
    assert payload["access_token"]

    database_path = Path(auth._database_path())
    with sqlite3.connect(database_path) as connection:
        password_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?",
            (VALID_CREDENTIALS["email"],),
        ).fetchone()[0]
    assert VALID_CREDENTIALS["password"] not in password_hash


def test_browser_session_uses_httponly_cookie_and_hides_token(
    client: TestClient,
) -> None:
    auth.create_user(**VALID_CREDENTIALS)

    response = client.post("/auth/session", json=VALID_CREDENTIALS)
    cookie = client.cookies.get(SESSION_COOKIE_NAME)

    assert response.status_code == 200
    assert response.json() == {"email": VALID_CREDENTIALS["email"], "role": "user"}
    assert "access_token" not in response.json()
    assert cookie
    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert f"path={SESSION_COOKIE_PATH.lower()}" in set_cookie
    assert f"{SESSION_COOKIE_NAME}={cookie}" in response.headers["set-cookie"]

    current_user = client.get(
        "/auth/me",
        headers={"Cookie": f"{SESSION_COOKIE_NAME}={cookie}"},
    )
    assert current_user.status_code == 200
    assert current_user.json() == {
        "email": VALID_CREDENTIALS["email"],
        "role": "user",
    }


def test_browser_session_cookie_can_be_marked_secure(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")
    auth.create_user(**VALID_CREDENTIALS)

    response = client.post("/auth/session", json=VALID_CREDENTIALS)

    assert response.status_code == 200
    assert "secure" in response.headers["set-cookie"].lower()


def test_login_rejects_wrong_password(client: TestClient) -> None:
    auth.create_user(**VALID_CREDENTIALS)

    response = client.post(
        "/auth/login",
        json={**VALID_CREDENTIALS, "password": "WrongPassword123"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Email atau password tidak valid."}


def test_me_requires_and_validates_bearer_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    ).status_code == 401

    auth.create_user(**VALID_CREDENTIALS)
    token = client.post("/auth/login", json=VALID_CREDENTIALS).json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {"email": VALID_CREDENTIALS["email"], "role": "user"}


def test_logout_revokes_token(client: TestClient) -> None:
    auth.create_user(**VALID_CREDENTIALS)
    token = client.post("/auth/login", json=VALID_CREDENTIALS).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_browser_logout_clears_and_revokes_cookie_session(
    client: TestClient,
) -> None:
    auth.create_user(**VALID_CREDENTIALS)
    login_response = client.post("/auth/session", json=VALID_CREDENTIALS)
    cookie = client.cookies.get(SESSION_COOKIE_NAME)
    headers = {"Cookie": f"{SESSION_COOKIE_NAME}={cookie}"}

    response = client.post("/auth/logout", headers=headers)

    assert login_response.status_code == 200
    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_expired_session_is_rejected(client: TestClient) -> None:
    auth.create_user(**VALID_CREDENTIALS)
    token = client.post("/auth/login", json=VALID_CREDENTIALS).json()["access_token"]
    with sqlite3.connect(auth._database_path()) as connection:
        connection.execute("UPDATE sessions SET expires_at = 0")

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_expired_jwt_is_rejected(client: TestClient) -> None:
    expired_token = jwt.encode(
        {
            "iss": auth.JWT_ISSUER,
            "sub": VALID_CREDENTIALS["email"],
            "jti": "expired-session",
            "iat": int(time.time()) - 120,
            "exp": int(time.time()) - 60,
        },
        "test-secret-that-is-long-enough-123456",
        algorithm="HS256",
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401


def test_health_check_remains_available(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "user-service"}
