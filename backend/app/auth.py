"""Optional user accounts (docs/SRS.md FR-U). Off unless AUTH_ENABLED=1; the rest of the app never depends on it.

Stored, in a SQLite file of its own (AUTH_DB, gitignored): email in lower case, argon2id password hash, creation
time; and for each sign-in a SHA-256 of the session token with its expiry. The token itself lives only in an
httpOnly cookie. Nothing here is linked to questions or the usage log, and no email or password is logged.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

log = logging.getLogger("ip_sakti.auth")
COOKIE = "ipsakti_session"
RE_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
BAD_LOGIN = "Invalid email or password"
HASHER = PasswordHasher()                       # argon2id with the library's recommended parameters
# Verified when the email is unknown, so that an unknown email takes about as long as a wrong password.
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(16))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
"""


class EmailTaken(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccountStore:
    def __init__(self, path: Path, session_days: int, clock: Callable[[], datetime] = _now):
        self.path, self.session_days, self.clock = path, session_days, clock
        self._ready = False

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """One connection per operation: committed on success, always closed."""
        if not self._ready:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            if not self._ready:
                db.executescript(SCHEMA)
                self._ready = True
            with db:
                yield db
        finally:
            db.close()

    def create(self, email: str, password: str) -> tuple[int, dict]:
        created = self.clock().isoformat(timespec="seconds")
        hashed = HASHER.hash(password)
        try:
            with self._db() as db:
                cursor = db.execute("INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                                    (email, hashed, created))
                return cursor.lastrowid, {"email": email, "created_at": created}
        except sqlite3.IntegrityError as e:
            raise EmailTaken from e

    def check(self, email: str, password: str) -> tuple[int, dict] | None:
        with self._db() as db:
            row = db.execute("SELECT id, password_hash, created_at FROM users WHERE email = ?", (email,)).fetchone()
        try:
            HASHER.verify(row[1] if row else DUMMY_HASH, password)
        except (VerificationError, InvalidHashError):
            return None
        if row is None:
            return None
        if HASHER.check_needs_rehash(row[1]):
            with self._db() as db:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (HASHER.hash(password), row[0]))
        return row[0], {"email": email, "created_at": row[2]}

    def start_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        expires = self.clock() + timedelta(days=self.session_days)
        with self._db() as db:
            db.execute("DELETE FROM sessions WHERE expires_at <= ?", (self.clock().isoformat(timespec="seconds"),))
            db.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                       (_digest(token), user_id, expires.isoformat(timespec="seconds")))
        return token

    def user_for(self, token: str | None) -> tuple[int, dict] | None:
        if not token:
            return None
        with self._db() as db:
            row = db.execute(
                "SELECT u.id, u.email, u.created_at, s.expires_at FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token_hash = ?", (_digest(token),)).fetchone()
        if row is None or datetime.fromisoformat(row[3]) <= self.clock():
            return None
        return row[0], {"email": row[1], "created_at": row[2]}

    def end_session(self, token: str | None) -> None:
        if token:
            with self._db() as db:
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))

    def delete(self, user_id: int) -> None:
        with self._db() as db:
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))      # sessions go with it (cascade)


@dataclass
class Settings:
    enabled: bool
    store: AccountStore
    session_days: int
    cookie_secure: bool


def settings_from_env(root: Path) -> Settings:
    days = max(1, int(os.environ.get("SESSION_DAYS", "7")))
    path = Path(os.environ.get("AUTH_DB") or root / "data" / "auth" / "users.db")
    return Settings(enabled=os.environ.get("AUTH_ENABLED", "0") == "1", store=AccountStore(path, days),
                    session_days=days, cookie_secure=os.environ.get("AUTH_COOKIE_SECURE", "0") == "1")


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise(cls, value: str) -> str:
        value = value.strip().lower()
        if not RE_EMAIL.fullmatch(value):
            raise ValueError("enter a valid email address")       # never repeats what was typed
        return value


class Registration(Credentials):
    password: str = Field(..., min_length=8, max_length=128)
    consent_version: str | None = Field(None, max_length=40)


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message})


def router(settings: Callable[[], Settings], notice_version: Callable[[], str]) -> APIRouter:
    """The /api/auth routes. `settings` is read on every request, so tests (and the flag) can change it."""

    def enabled() -> Settings:
        current = settings()
        if not current.enabled:
            raise HTTPException(404, "Not Found")
        return current

    def own_page(request: Request) -> None:
        """CSRF defence: another site cannot add a custom header to a request without a CORS permission."""
        if not request.headers.get("x-requested-with"):
            raise HTTPException(403, "Missing X-Requested-With header")

    changes = [Depends(enabled), Depends(own_page)]
    api = APIRouter(prefix="/api/auth", tags=["accounts"])

    def signed_in(current: Settings, request: Request, user_id: int, body: dict, status: int) -> JSONResponse:
        current.store.end_session(request.cookies.get(COOKIE))       # no leftover session on this browser
        reply = JSONResponse(status_code=status, content=body)
        reply.set_cookie(COOKIE, current.store.start_session(user_id), max_age=current.session_days * 86400,
                         httponly=True, samesite="lax", path="/api",
                         secure=current.cookie_secure or request.url.scheme == "https")
        return reply

    def signed_out(body: dict) -> JSONResponse:
        reply = JSONResponse(body)
        reply.delete_cookie(COOKIE, path="/api")
        return reply

    @api.post("/register", status_code=201, dependencies=changes)
    def register(req: Registration, request: Request):
        current = settings()
        if req.consent_version != notice_version():
            return _error(403, "consent_required", "Please read and accept the privacy notice before registering.")
        try:
            user_id, user = current.store.create(req.email, req.password)
        except EmailTaken:
            return _error(409, "email_taken", "An account could not be created with this email. Try signing in.")
        log.info("account created")
        return signed_in(current, request, user_id, user, 201)

    @api.post("/login", dependencies=changes)
    def login(req: Credentials, request: Request):
        current = settings()
        found = current.store.check(req.email, req.password)
        if found is None:
            return _error(401, "invalid_login", BAD_LOGIN)
        return signed_in(current, request, found[0], found[1], 200)

    @api.post("/logout", dependencies=changes)
    def logout(request: Request):
        settings().store.end_session(request.cookies.get(COOKIE))
        return signed_out({"ok": True})

    @api.get("/me", dependencies=[Depends(enabled)])
    def me(request: Request):
        found = settings().store.user_for(request.cookies.get(COOKIE))
        return found[1] if found else _error(401, "not_signed_in", "You are not signed in.")

    @api.delete("/account", dependencies=changes)
    def delete_account(request: Request):
        current = settings()
        found = current.store.user_for(request.cookies.get(COOKIE))
        if found is None:
            return _error(401, "not_signed_in", "You are not signed in.")
        current.store.delete(found[0])
        log.info("account deleted")
        return signed_out({"ok": True})

    return api
