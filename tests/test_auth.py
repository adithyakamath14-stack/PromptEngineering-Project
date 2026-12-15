"""Optional accounts (SRS FR-U): register, sign in, sessions, deletion, the off switch, and what is stored or logged."""
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import backend.app.main as M
from backend.app.auth import COOKIE, AccountStore, Settings
from backend.app.privacy import CONTACT_PENDING, notice
from tests.conftest import isolate

EMAIL, PASSWORD = "asha@example.org", "correct horse battery"
HEADERS = {"X-Requested-With": "ipsakti"}


def settings(tmp_path, enabled=True, clock=None):
    store = AccountStore(tmp_path / "users.db", 7, **({"clock": clock} if clock else {}))
    return Settings(enabled=enabled, store=store, session_days=7, cookie_secure=False)


@pytest.fixture
def auth(client, monkeypatch, tmp_path):
    monkeypatch.setattr(M, "AUTH", settings(tmp_path))
    return client


def register(client, email=EMAIL, password=PASSWORD, **extra):
    return client.post("/api/auth/register", headers=HEADERS, json={
        "email": email, "password": password, "consent_version": M.PRIVACY["version"], **extra})


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/api/auth/login", headers=HEADERS, json={"email": email, "password": password})


def test_register_signs_in_and_stores_only_hashes(auth, tmp_path):
    r = register(auth, email="  Asha@Example.ORG ")
    assert r.status_code == 201 and r.json()["email"] == EMAIL and set(r.json()) == {"email", "created_at"}
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie and "secure" not in cookie
    token = auth.cookies.get(COOKIE)
    assert auth.get("/api/auth/me").json()["email"] == EMAIL
    db = sqlite3.connect(tmp_path / "users.db")
    try:
        columns = [c[1] for c in db.execute("PRAGMA table_info(users)")]
        stored = db.execute("SELECT email, password_hash FROM users").fetchone()
        sessions = db.execute("SELECT token_hash FROM sessions").fetchall()
    finally:
        db.close()
    assert columns == ["id", "email", "password_hash", "created_at"]
    assert stored[0] == EMAIL and stored[1].startswith("$argon2id$") and PASSWORD not in stored[1]
    assert len(sessions) == 1 and sessions[0][0] != token
    raw = (tmp_path / "users.db").read_bytes()
    assert PASSWORD.encode() not in raw and token.encode() not in raw


def test_duplicate_email_is_refused_whatever_the_case(auth):
    assert register(auth).status_code == 201
    r = register(auth, email=EMAIL.upper(), password="another password")
    assert r.status_code == 409 and r.json()["error"] == "email_taken"


@pytest.mark.parametrize("email,password", [(EMAIL, "wrong password"), ("nobody@example.org", PASSWORD)])
def test_wrong_password_and_unknown_email_give_the_same_answer(auth, email, password):
    register(auth)
    auth.cookies.clear()
    r = login(auth, email, password)
    assert r.status_code == 401 and r.json() == {"error": "invalid_login", "message": "Invalid email or password"}
    assert "set-cookie" not in r.headers


def test_me_without_cookie_is_401(auth):
    r = auth.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["error"] == "not_signed_in"
    auth.cookies.set(COOKIE, "made-up-token")
    assert auth.get("/api/auth/me").status_code == 401


def test_sign_in_then_out(auth):
    register(auth)
    auth.cookies.clear()
    assert login(auth).status_code == 200
    token = auth.cookies.get(COOKIE)
    assert auth.post("/api/auth/logout", headers=HEADERS).json() == {"ok": True}
    assert auth.get("/api/auth/me").status_code == 401
    auth.cookies.set(COOKIE, token)                        # a copied cookie is useless after sign-out
    assert auth.get("/api/auth/me").status_code == 401


def test_delete_account_removes_the_user_and_every_session(auth, tmp_path):
    register(auth)
    first = auth.cookies.get(COOKIE)
    auth.cookies.clear()
    login(auth)                                            # a second device
    assert auth.delete("/api/auth/account", headers=HEADERS).json() == {"ok": True}
    auth.cookies.set(COOKIE, first)
    assert auth.get("/api/auth/me").status_code == 401
    auth.cookies.clear()
    assert login(auth).status_code == 401
    assert auth.delete("/api/auth/account", headers=HEADERS).status_code == 401
    db = sqlite3.connect(tmp_path / "users.db")
    try:
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    finally:
        db.close()


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": PASSWORD}, {"email": EMAIL, "password": "short"},
    {"email": EMAIL, "password": "x" * 129}, {"email": EMAIL}, {"password": PASSWORD},
    {"email": EMAIL, "password": PASSWORD, "admin": True},
])
def test_invalid_registration_is_400_and_repeats_nothing(auth, body):
    r = auth.post("/api/auth/register", headers=HEADERS, json=body)
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"
    assert "not-an-email" not in r.text and PASSWORD not in r.text and "x" * 20 not in r.text


@pytest.mark.parametrize("sent", [None, "an-older-version"])
def test_registration_needs_the_current_consent(auth, sent):
    r = register(auth, consent_version=sent)
    assert r.status_code == 403 and r.json()["error"] == "consent_required"
    assert login(auth).status_code == 401                  # nothing was created


@pytest.mark.parametrize("method,path", [("post", "/api/auth/register"), ("post", "/api/auth/login"),
                                         ("post", "/api/auth/logout"), ("delete", "/api/auth/account")])
def test_changing_requests_need_the_custom_header(auth, method, path):
    kwargs = {"json": {"email": EMAIL, "password": PASSWORD}} if method == "post" else {}
    assert getattr(auth, method)(path, **kwargs).status_code == 403


@pytest.mark.parametrize("method,path", [("post", "/api/auth/register"), ("post", "/api/auth/login"),
                                         ("post", "/api/auth/logout"), ("get", "/api/auth/me"),
                                         ("delete", "/api/auth/account")])
def test_flag_off_means_no_account_endpoints(client, monkeypatch, tmp_path, method, path):
    monkeypatch.setattr(M, "AUTH", settings(tmp_path, enabled=False))
    kwargs = {"headers": HEADERS, "json": {"email": EMAIL, "password": PASSWORD}} if method == "post" else {}
    assert getattr(client, method)(path, **kwargs).status_code == 404
    assert not (tmp_path / "users.db").exists()


def test_accounts_are_off_by_default_and_the_rest_works_without_one(client, monkeypatch):
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert not M.auth.settings_from_env(M.ROOT).enabled
    assert client.post("/ask", json={"question": "Do I need approval?"}).status_code == 200


def test_sessions_expire(client, monkeypatch, tmp_path):
    now = [datetime(2026, 12, 1, tzinfo=timezone.utc)]
    monkeypatch.setattr(M, "AUTH", settings(tmp_path, clock=lambda: now[0]))
    register(client)
    now[0] += timedelta(days=6)
    assert client.get("/api/auth/me").status_code == 200
    now[0] += timedelta(days=2)
    assert client.get("/api/auth/me").status_code == 401


def test_login_and_register_are_rate_limited(auth, monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    monkeypatch.setitem(M.LIMITS, "auth", M.RateLimiter(2))
    codes = [login(auth).status_code for _ in range(3)]
    assert codes == [401, 401, 429]
    assert register(auth).status_code == 429
    assert auth.post("/api/auth/logout", headers=HEADERS).status_code == 200     # not an attempt


def test_no_email_or_password_in_any_log(auth, caplog):
    with caplog.at_level(logging.DEBUG, logger="ip_sakti"):
        register(auth)
        login(auth, password="wrong password")
        login(auth)
        auth.delete("/api/auth/account", headers=HEADERS)
    server_lines = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("ip_sakti"))
    assert "account created" in server_lines
    audit = auth.audit.read_text(encoding="utf-8") if auth.audit.exists() else ""
    for secret in (EMAIL, "asha", PASSWORD, "wrong password"):
        assert secret not in server_lines and secret not in audit


def test_notice_mentions_accounts_only_when_they_are_on():
    plain, with_accounts = notice(30), notice(30, account_days=7)
    assert "Accounts" not in [s["heading"] for s in plain["text"]["en"]["sections"]]
    assert plain["version"] != with_accounts["version"]
    section = with_accounts["text"]["en"]["sections"][-1]
    text = " ".join(section["items"])
    assert section["heading"] == "Accounts" and CONTACT_PENDING in text and "7 days" in text and "hash" in text
    assert "complian" not in text.lower()
    hindi = with_accounts["text"]["hi"]["sections"][-1]
    assert "pending" in hindi["heading"] and hindi["items"] == section["items"]      # English, not machine Hindi
    assert len(with_accounts["text"]["hi"]["sections"]) == len(with_accounts["text"]["en"]["sections"])


def test_cookie_is_secure_over_https(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(M, "AUTH", settings(tmp_path))
    monkeypatch.setattr(M, "load_chunks", lambda: [])
    monkeypatch.setattr(M, "load_registry", lambda verified_only=True: [])
    with TestClient(M.app, base_url="https://testserver") as https:
        assert "secure" in register(https).headers["set-cookie"].lower()
