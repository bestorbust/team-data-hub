import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from google.auth.exceptions import TransportError
from google.oauth2 import id_token
from app.auth.google_transport import google_request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Team, TeamMembership, AuthSession
from app.auth.security import (
    COOKIE_NAME,
    create_session,
    get_current_user,
    hash_token,
    require_app_request
)


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=1, max_length=10000)


def verify_google_token(credential: str):
    client_id = os.getenv("GOOGLE_CLIENT_ID")

    if not client_id:
        raise HTTPException(503, "Google Sign-In not configured")

    try:
        return id_token.verify_oauth2_token(
            credential,
            google_request,
            client_id
        )
    except ValueError:
        raise HTTPException(401, "Invalid Google credential")
    except TransportError:
        raise HTTPException(503, "Google verification is temporarily unavailable. Please try again.")


@router.get("/config")
def auth_config():
    return {
        "google_client_id": os.getenv("GOOGLE_CLIENT_ID", "")
    }


@router.post("/google", dependencies=[Depends(require_app_request)])
def google_login(
    payload: GoogleLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):

    identity = verify_google_token(payload.credential)

    email = identity.get("email", "").strip().lower()
    google_sub = identity.get("sub")

    if not google_sub or not identity.get("email_verified"):
        raise HTTPException(401, "Unverified Google account")

    if not (email.endswith("@gmail.com") or identity.get("hd")):
        raise HTTPException(403, "Use Gmail or Google Workspace")

    user = db.scalar(
        select(User).where(User.google_sub == google_sub)
    )

    if user is None:
        user = db.scalar(
            select(User)
            .where(User.email == email)
            .with_for_update()
        )

        if user is None:
            raise HTTPException(403, "Account not invited")

        if user.google_sub and user.google_sub != google_sub:
            raise HTTPException(403, "Account identity mismatch")

        if not user.is_active:
            raise HTTPException(403, "Account disabled")

        user.google_sub = google_sub

    if not user.is_active:
        raise HTTPException(403, "Account disabled")

    old_token = request.cookies.get(COOKIE_NAME)

    if old_token:
        old_session = db.get(AuthSession, hash_token(old_token))

        if old_session:
            db.delete(old_session)

    profile = profile_data(user, db)
    create_session(db, user, response)

    return {"message": "Login successful", "profile": profile}


@router.get("/me")
def get_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return profile_data(user, db)


def profile_data(user: User, db: Session):

    memberships = db.execute(
        select(TeamMembership, Team)
        .join(Team, Team.id == TeamMembership.team_id)
        .where(TeamMembership.user_id == user.id)
    ).all()

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "platform_role": user.platform_role,
        "teams": [
            {
                "id": team.id,
                "name": team.name,
                "organisation_id": team.organisation_id,
                "role": membership.role_id
            }
            for membership, team in memberships
        ]
    }


@router.post("/logout", dependencies=[Depends(require_app_request)])
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):

    token = request.cookies.get(COOKIE_NAME)

    if token:
        session = db.get(AuthSession, hash_token(token))

        if session:
            db.delete(session)
            db.commit()

    response.delete_cookie(COOKIE_NAME, path="/")

    return {"message": "Logged out"}
