import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import session
from .models import LoginSession, Organization, Role, User

Db = Annotated[Session, Depends(session)]
ORIGIN = os.getenv("MEDISHARE_ORIGIN", "http://localhost:5173")
DEMO = os.getenv("MEDISHARE_MODE", "demo") == "demo"
SECRET = os.getenv("MEDISHARE_SECRET") or (secrets.token_urlsafe(48) if DEMO else "")
if not DEMO and len(SECRET) < 32:
    raise RuntimeError("Set MEDISHARE_SECRET to at least 32 characters.")
TTL = 8 * 3600
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(32))
attempts = defaultdict(deque)
attempt_lock = Lock()


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=128)


def public_user(user, db):
    org = db.get(Organization, user.org_id) if user.org_id else None
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "org_id": user.org_id,
        "active": user.active,
        "organization": org.name if org else None,
        "org_status": org.status if org else None,
    }


def login(body: Login, request: Request, response: Response, db: Db):
    ip = request.client.host if request.client else "local"
    current = time.monotonic()
    with attempt_lock:
        if len(attempts) > 1024:
            for key in list(attempts):
                if attempts[key][-1] <= current - 60:
                    del attempts[key]
        if ip not in attempts and len(attempts) >= 4096:
            raise HTTPException(429, "Login temporarily busy. Try again in one minute.")
        recent = attempts[ip]
        while recent and recent[0] <= current - 60:
            recent.popleft()
        if len(recent) >= 25:
            raise HTTPException(429, "Too many login attempts. Try again in one minute.")
        recent.append(current)
    user = db.scalar(select(User).where(User.email == body.email.casefold()))
    try:
        hasher.verify(user.password_hash if user else dummy, body.password)
    except VerificationError:
        raise HTTPException(401, "Invalid email or password.") from None
    if not user or not user.active:
        raise HTTPException(401, "Invalid email or password.")
    sid, csrf, exp = secrets.token_hex(20), secrets.token_urlsafe(32), int(time.time()) + TTL
    db.add(LoginSession(id=sid, user_id=user.id, expires=exp))
    db.commit()
    token = jwt.encode({"sub": str(user.id), "jti": sid, "exp": exp, "csrf": csrf}, SECRET, algorithm="HS256")
    response.set_cookie("medishare", token, max_age=TTL, httponly=True, secure=not DEMO, samesite="strict")
    response.set_cookie("medishare_csrf", csrf, max_age=TTL, secure=not DEMO, samesite="strict")
    return public_user(user, db)


def claims(request):
    try:
        payload = jwt.decode(
            request.cookies.get("medishare", ""),
            SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "jti", "csrf"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in to continue.") from None
    if request.method not in {"GET", "HEAD", "OPTIONS"} and not secrets.compare_digest(
        payload["csrf"], request.headers.get("X-CSRF-Token", "")
    ):
        raise HTTPException(403, "Your session check failed. Refresh and try again.")
    return payload


def authenticated(request: Request, db: Db):
    payload = claims(request)
    sid = db.get(LoginSession, payload["jti"])
    user = db.get(User, int(payload["sub"]))
    if (
        not sid
        or sid.user_id != int(payload["sub"])
        or sid.expires <= time.time()
        or not user
        or not user.active
    ):
        raise HTTPException(401, "Sign in to continue.")
    return user


Actor = Annotated[User, Depends(authenticated)]


def logout(request: Request, response: Response, actor: Actor, db: Db):
    sid = db.get(LoginSession, claims(request)["jti"])
    db.delete(sid)
    db.commit()
    response.delete_cookie("medishare", secure=not DEMO, httponly=True, samesite="strict")
    response.delete_cookie("medishare_csrf", secure=not DEMO, samesite="strict")
    return {"signed_out": True}


def require(actor, *roles):
    if actor.role not in roles:
        raise HTTPException(403, "Your role cannot perform this action.")


def own(actor, org_id, *staff):
    if actor.role not in staff and (not actor.org_id or actor.org_id != org_id):
        raise HTTPException(404, "Record not found.")


def org_verified(db, org_id):
    org = db.get(Organization, org_id) if org_id else None
    return org is not None and org.status == "VERIFIED"


def active_org(db, actor):
    if not org_verified(db, actor.org_id):
        raise HTTPException(403, "Organization verification is required.")


STAFF = (Role.ADMIN, Role.VERIFIER)
