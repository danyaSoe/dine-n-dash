import base64
import binascii
import hashlib
import hmac
import os
import re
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
_PBKDF2_MAX_ROUNDS = 1_000_000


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
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        user_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(users)")
        }
        if "created_at" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN created_at INTEGER NOT NULL DEFAULT 0"
            )

        session_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(sessions)")
        }
        if session_columns and "token_hash" not in session_columns:
            # Legacy JWT sessions cannot be used as hashes of the new cookie tokens.
            connection.execute("DROP TABLE sessions")

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS sessions_expires_at_idx
            ON sessions(expires_at)
            """
        )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_LENGTH,
    )
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if ":" in stored_hash:
        try:
            salt_hex, digest_hex = stored_hash.split(":", 1)
            salt = bytes.fromhex(salt_hex)
            expected_digest = bytes.fromhex(digest_hex)
        except ValueError:
            return False
        if len(salt) != 16 or len(expected_digest) != _SCRYPT_LENGTH:
            return False
        candidate_digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
            dklen=len(expected_digest),
        )
        return hmac.compare_digest(candidate_digest, expected_digest)

    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        rounds = int(parts[1])
        salt_text = parts[2]
        encoded_digest = parts[3]
        if not 1 <= rounds <= _PBKDF2_MAX_ROUNDS:
            return False
        if not re.fullmatch(r"[A-Za-z0-9+/=_-]+", salt_text):
            return False
        if not re.fullmatch(r"[A-Za-z0-9+/=_-]+", encoded_digest):
            return False
        expected_digest = base64.b64decode(
            encoded_digest + "=" * (-len(encoded_digest) % 4),
            altchars=b"-_",
            validate=True,
        )
        encoded_salt = salt_text.encode("ascii")
    except (ValueError, UnicodeEncodeError, binascii.Error):
        return False

    if len(expected_digest) != 32 or len(encoded_salt) < 8:
        return False

    def matches_salt(salt: bytes) -> bool:
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            rounds,
            dklen=len(expected_digest),
        )
        return hmac.compare_digest(candidate_digest, expected_digest)

    if matches_salt(encoded_salt):
        return True

    try:
        decoded_salt = base64.b64decode(
            salt_text + "=" * (-len(salt_text) % 4),
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, binascii.Error):
        return False
    return len(decoded_salt) >= 8 and matches_salt(decoded_salt)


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


def update_password_hash(email: str, password_hash: str) -> None:
    initialize_storage()
    with _connection() as connection:
        connection.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (password_hash, email),
        )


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


def _initialize_places() -> None:
    initialize_storage()
    with _connection() as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS personal_places (email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE, restaurant_id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(email, restaurant_id))")


def list_personal_places(email: str) -> list[dict]:
    import json
    _initialize_places()
    with _connection() as connection:
        rows = connection.execute("SELECT payload FROM personal_places WHERE email = ? ORDER BY rowid DESC", (email,)).fetchall()
    return [json.loads(row["payload"]) for row in rows]


def write_personal_place(email: str, value: dict) -> None:
    import json
    _initialize_places()
    with _connection() as connection:
        if not value["favorite"] and not value["visited"] and not value["review"] and value["rating"] is None:
            connection.execute("DELETE FROM personal_places WHERE email = ? AND restaurant_id = ?", (email, value["restaurant_id"]))
        else:
            connection.execute("INSERT INTO personal_places(email, restaurant_id, payload) VALUES (?, ?, ?) ON CONFLICT(email, restaurant_id) DO UPDATE SET payload = excluded.payload", (email, value["restaurant_id"], json.dumps(value)))
