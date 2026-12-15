import hashlib
import os
import secrets
import time

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, AuthSession


COOKIE_NAME = "datahub_session"
SESSION_DURATION = 8 * 60 * 60


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User, response: Response):
    token = secrets.token_urlsafe(32)

    db.add(
        AuthSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=int(time.time()) + SESSION_DURATION
        )
    )

    db.commit()

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=os.getenv("APP_ENV") != "development",
        samesite="strict",
        max_age=SESSION_DURATION,
        path="/"
    )


def require_app_request(request: Request):
    if request.headers.get("X-DataHub-Request") != "1":
        raise HTTPException(403, "Invalid application request")


def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:

    token = request.cookies.get(COOKIE_NAME)

    if not token:
        raise HTTPException(401, "Sign-in required")

    session = db.get(AuthSession, hash_token(token))

    if not session or session.expires_at <= time.time():
        raise HTTPException(401, "Session expired or invalid")

    user = db.get(User, session.user_id)

    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable")

    return user


def require_admin(
    user: User = Depends(get_current_user)
) -> User:

    if user.platform_role != "admin":
        raise HTTPException(403, "Administrator access required")

    return user