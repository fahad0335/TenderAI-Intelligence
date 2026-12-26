"""Local accounts. The browser never supplies a user ID or a database path."""

import re
import secrets
import sqlite3
import time
from hashlib import sha256

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from .database import Account


def address(email):
    value = email.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", value, re.ASCII):
        raise ValueError("Enter a valid email address.")
    return value


def _hash(password):
    return Argon2id(
        salt=secrets.token_bytes(16), length=32, iterations=3, lanes=1, memory_cost=65536
    ).derive_phc_encoded(password.encode())


def register(database, email, password):
    email = address(email)
    if not 12 <= len(password) <= 128 or password.isspace():
        raise ValueError("Use a passphrase of 12–128 characters.")
    encoded = _hash(password)
    try:
        with database.transaction() as db:
            db.execute("INSERT INTO users(email,password_hash) VALUES(?,?)", (email, encoded))
    except sqlite3.IntegrityError:
        raise ValueError("Account unavailable. Try signing in.") from None


def login(database, email, password):
    email = address(email)
    error = "Incorrect credentials or temporarily locked. After five attempts wait one minute."
    if len(password) > 128:
        raise ValueError(error)
    with database.transaction() as db:
        row = db.execute(
            "SELECT id,password_hash,locked_until FROM users WHERE email=?", (email,)
        ).fetchone()
    now = int(time.time())
    if not row:
        _hash(password)
        raise ValueError(error)
    if row["locked_until"] > now:
        raise ValueError(error)
    try:
        Argon2id.verify_phc_encoded(password.encode(), row["password_hash"])
    except InvalidKey:
        with database.transaction() as db:
            db.execute(
                """UPDATE users SET failed=(failed+1)%5,
                       locked_until=CASE WHEN failed>=4 THEN ? ELSE locked_until END WHERE id=?""",
                (now + 60, row["id"]),
            )
        raise ValueError(error) from None
    token = secrets.token_urlsafe(32)
    with database.transaction() as db:
        db.execute("DELETE FROM sessions WHERE expires<=? OR idle_until<=?", (now, now))
        db.execute("UPDATE users SET failed=0,locked_until=0 WHERE id=?", (row["id"],))
        db.execute(
            "INSERT INTO sessions VALUES(?,?,?,?)",
            (sha256(token.encode()).digest(), row["id"], now + 43200, now + 1800),
        )
    return token


def logout(database, state):
    try:
        if token := state.get("auth"):
            with database.transaction() as db:
                db.execute(
                    "DELETE FROM sessions WHERE digest=?", (Account(database, token).digest,)
                )
    finally:
        state.clear()
