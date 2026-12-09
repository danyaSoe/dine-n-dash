import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import jwt

PASSWORD_HASH_ITERATIONS = 600_000
JWT_ISSUER = "dine-n-dash-user-service"


def _database_path() -> Path:
    return Path(os.getenv("AUTH_DATABASE_PATH", "./data/users.sqlite3"))


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes.")
    return secret


def access_token_ttl_seconds() -> int:
    try:
        minutes = int(os.getenv("JWT_ACCESS_TOKEN_TTL_MINUTES", "15"))
    except ValueError as exc:
        raise RuntimeError("JWT_ACCESS_TOKEN_TTL_MINUTES must be an integer.") from exc
    if minutes < 1:
        raise RuntimeError("JWT_ACCESS_TOKEN_TTL_MINUTES must be positive.")
    return minutes * 60


def auth_cookie_secure() -> bool:
    value = os.getenv("AUTH_COOKIE_SECURE", "false").strip().lower()
    if value not in {"true", "false"}:
        raise RuntimeError("AUTH_COOKIE_SECURE must be 'true' or 'false'.")
    return value == "true"


def validate_configuration() -> None:
    _jwt_secret()
    access_token_ttl_seconds()
    auth_cookie_secure()


def _connect() -> sqlite3.Connection:
    path = _database_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=5)
    path.chmod(0o600)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database() -> None:
    with _connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user'
            );
            CREATE TABLE IF NOT EXISTS sessions (
                jti TEXT PRIMARY KEY,
                email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL,
                revoked_at INTEGER
            );
            CREATE INDEX IF NOT EXISTS sessions_email_idx ON sessions(email);
            """
        )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_HASH_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations, encoded_salt, encoded_digest = password_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        expected = base64.urlsafe_b64decode(encoded_digest.encode("ascii"))
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            base64.urlsafe_b64decode(encoded_salt.encode("ascii")),
            int(iterations),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def create_user(email: str, password: str, role: str = "user") -> None:
    if role not in {"user", "admin"}:
        raise ValueError("Role must be either 'user' or 'admin'.")
    initialize_database()
    try:
        with _connection() as connection:
            connection.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?)",
                (email.strip().lower(), hash_password(password), role),
            )
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with that email already exists.") from exc


def login(email: str, password: str) -> dict[str, Any]:
    _jwt_secret()
    ttl = access_token_ttl_seconds()
    normalized_email = email.strip().lower()
    now = int(time.time())
    with _connection() as connection:
        connection.execute(
            "DELETE FROM sessions WHERE expires_at <= ? OR revoked_at IS NOT NULL",
            (now,),
        )
        user = connection.execute(
            "SELECT email, password_hash, role FROM users WHERE email = ?",
            (normalized_email,),
        ).fetchone()
        if user is None or not _verify_password(password, user["password_hash"]):
            raise PermissionError("Email atau password tidak valid.")

        jti = secrets.token_urlsafe(24)
        expires_at = now + ttl
        connection.execute(
            "INSERT INTO sessions (jti, email, expires_at) VALUES (?, ?, ?)",
            (jti, normalized_email, expires_at),
        )

    token = jwt.encode(
        {
            "iss": JWT_ISSUER,
            "sub": normalized_email,
            "role": user["role"],
            "jti": jti,
            "iat": now,
            "exp": expires_at,
        },
        _jwt_secret(),
        algorithm="HS256",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": ttl,
        "user": {"email": normalized_email, "role": user["role"]},
    }


def get_active_session(token: str) -> dict[str, str]:
    try:
        claims = jwt.decode(
            token,
            _jwt_secret(),
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "iss", "jti", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise PermissionError("Sesi tidak valid atau telah kedaluwarsa.") from exc

    now = int(time.time())
    with _connection() as connection:
        session = connection.execute(
            """
            SELECT users.email, users.role
            FROM sessions
            JOIN users ON users.email = sessions.email
            WHERE sessions.jti = ?
              AND sessions.email = ?
              AND sessions.expires_at > ?
              AND sessions.revoked_at IS NULL
            """,
            (claims["jti"], claims["sub"], now),
        ).fetchone()
    if session is None:
        raise PermissionError("Sesi tidak valid atau telah kedaluwarsa.")
    return {"email": session["email"], "role": session["role"], "jti": claims["jti"]}


def revoke_session(jti: str) -> None:
    with _connection() as connection:
        connection.execute(
            "UPDATE sessions SET revoked_at = ? WHERE jti = ? AND revoked_at IS NULL",
            (int(time.time()), jti),
        )
