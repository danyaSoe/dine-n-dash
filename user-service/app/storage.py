import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_LENGTH = 32


def _database_path() -> str:
    return os.getenv("USER_DB_PATH", "./data/users.sqlite3")


def _connect() -> sqlite3.Connection:
    path = _database_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_storage() -> None:
    with _connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS sessions_expires_at_idx
                ON sessions(expires_at);
            """
        )


def hash_password(password: str, salt_and_digest: str | None = None) -> str:
    if salt_and_digest is None:
        salt = secrets.token_bytes(16)
    else:
        salt = bytes.fromhex(salt_and_digest)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_LENGTH,
    )
    return f"{salt.hex()}:{digest.hex()}"


def create_account(email: str, password_hash: str) -> bool:
    initialize_storage()
    try:
        with _connection() as connection:
            connection.execute(
                "INSERT INTO users(email, password_hash, created_at) VALUES (?, ?, ?)",
                (email, password_hash, int(time.time())),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def get_password_hash(email: str) -> str | None:
    initialize_storage()
    with _connection() as connection:
        row = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    return str(row["password_hash"]) if row else None


def create_session(email: str, token_hash: str, ttl_seconds: int) -> None:
    initialize_storage()
    now = int(time.time())
    with _connection() as connection:
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        connection.execute(
            "INSERT INTO sessions(token_hash, email, expires_at) VALUES (?, ?, ?)",
            (token_hash, email, now + ttl_seconds),
        )


def get_session_email(token_hash: str) -> str | None:
    initialize_storage()
    now = int(time.time())
    with _connection() as connection:
        row = connection.execute(
            "SELECT email FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash, now),
        ).fetchone()
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    return str(row["email"]) if row else None


def delete_session(token_hash: str) -> None:
    initialize_storage()
    with _connection() as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
