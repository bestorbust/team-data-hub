from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.auth.security import require_admin, require_app_request
from app.models import (
    AuthSession,
    User,
    Organisation,
    Team,
    OrganisationMembership,
    TeamMembership
)
from app.services.audit import record_audit, list_audit


router = APIRouter(
    prefix="/api/admin",
    tags=["Administration"],
    dependencies=[
        Depends(require_admin),
        Depends(require_app_request)
    ]
)


class NameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)


class TeamRequest(NameRequest):
    organisation_id: int


class InviteRequest(NameRequest):
    email: EmailStr
    team_id: int
    role: Literal["manager", "member"]


class AccountStatusRequest(BaseModel):
    is_active: bool


class UserEdit(NameRequest):
    email: EmailStr


class RoleEdit(BaseModel):
    role: Literal["manager", "member"]


def commit_edit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A record with these values already exists")


def renamed(db, model, item_id, name):
    item = db.get(model, item_id)
    if not item:
        raise HTTPException(404, "Record not found")
    item.name = name.strip()
    if not item.name:
        raise HTTPException(422, "Name required")
    return item


@router.patch("/organisations/{item_id}")
def edit_organisation(item_id: int, payload: NameRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    record_audit(db, admin, "update", "organisation", item_id, details={"name": payload.name})
    renamed(db, Organisation, item_id, payload.name)
    commit_edit(db)
    return {"message": "Organisation updated"}


@router.patch("/teams/{item_id}")
def edit_team(item_id: int, payload: NameRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    team = db.get(Team, item_id)
    record_audit(db, admin, "update", "team", item_id, team.organisation_id if team else None, {"name": payload.name})
    renamed(db, Team, item_id, payload.name)
    commit_edit(db)
    return {"message": "Team updated"}


@router.patch("/users/{item_id}")
def edit_user(item_id: int, payload: UserEdit, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    record_audit(db, admin, "update", "user", item_id, details={"name": payload.name, "email": str(payload.email).lower()})
    user = renamed(db, User, item_id, payload.name)
    email = str(payload.email).lower()
    if user.email != email:
        user.email = email
        user.google_sub = None
        db.execute(delete(AuthSession).where(AuthSession.user_id == item_id))
    commit_edit(db)
    return {"message": "User updated"}


@router.patch("/memberships/{user_id}/{team_id}")
def edit_membership(user_id: int, team_id: int, payload: RoleEdit, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    membership = db.get(TeamMembership, (user_id, team_id))
    if not membership:
        raise HTTPException(404, "Membership not found")
    membership.role_id = payload.role
    record_audit(db, admin, "update_role", "team_membership", f"{user_id}:{team_id}", membership.organisation_id, {"role": payload.role})
    commit_edit(db)
    return {"message": "Role updated"}


@router.delete("/memberships/{user_id}/{team_id}")
def remove_membership(user_id: int, team_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    membership = db.get(TeamMembership, (user_id, team_id))
    if not membership:
        raise HTTPException(404, "Membership not found")
    record_audit(db, admin, "remove", "team_membership", f"{user_id}:{team_id}", membership.organisation_id)
    db.delete(membership)
    commit_edit(db)
    return {"message": "Team membership removed"}


@router.get("/organisations")
def list_organisations(db: Session = Depends(get_db)):
    organisations = db.scalars(
        select(Organisation).order_by(Organisation.id)
    ).all()

    return [
        {"id": org.id, "name": org.name}
        for org in organisations
    ]


@router.post("/organisations", status_code=201)
def create_organisation(
    payload: NameRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    name = payload.name.strip()

    if not name:
        raise HTTPException(422, "Name required")

    organisation = Organisation(name=name)

    db.add(organisation)
    db.flush()
    record_audit(db, admin, "create", "organisation", organisation.id, details={"name": name})
    db.commit()
    db.refresh(organisation)

    return {
        "id": organisation.id,
        "name": organisation.name
    }


@router.get("/teams")
def list_teams(db: Session = Depends(get_db)):
    teams = db.scalars(
        select(Team).order_by(Team.id)
    ).all()

    return [
        {
            "id": team.id,
            "name": team.name,
            "organisation_id": team.organisation_id
        }
        for team in teams
    ]


@router.post("/teams", status_code=201)
def create_team(
    payload: TeamRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    if not db.get(Organisation, payload.organisation_id):
        raise HTTPException(404, "Organisation not found")

    name = payload.name.strip()

    if not name:
        raise HTTPException(422, "Name required")

    existing = db.scalar(
        select(Team).where(
            Team.name == name,
            Team.organisation_id == payload.organisation_id
        )
    )

    if existing:
        raise HTTPException(409, "Team already exists")

    team = Team(
        name=name,
        organisation_id=payload.organisation_id
    )

    db.add(team)
    db.flush()
    record_audit(db, admin, "create", "team", team.id, team.organisation_id, {"name": name})
    db.commit()
    db.refresh(team)

    return {"id": team.id, "name": team.name}


@router.post("/invite")
def invite_user(
    payload: InviteRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    team = db.get(Team, payload.team_id)

    if not team:
        raise HTTPException(404, "Team not found")

    name = payload.name.strip()
    if not name:
        raise HTTPException(422, "Name required")

    email = str(payload.email).lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None:
        user = User(
            email=email,
            name=name,
            is_active=True
        )

        db.add(user)
        db.flush()

    if user.platform_role == "admin":
        raise HTTPException(409, "Platform administrator account")

    org_key = (user.id, team.organisation_id)

    if not db.get(OrganisationMembership, org_key):
        db.add(
            OrganisationMembership(
                user_id=user.id,
                organisation_id=team.organisation_id
            )
        )
        db.flush()

    membership = db.get(
        TeamMembership, (user.id, team.id)
    )

    if membership:
        membership.role_id = payload.role

    else:
        db.add(
            TeamMembership(
                user_id=user.id,
                team_id=team.id,
                organisation_id=team.organisation_id,
                role_id=payload.role
            )
        )

    record_audit(db, admin, "invite_or_update_membership", "team_membership", f"{user.id}:{team.id}", team.organisation_id, {"role": payload.role})
    db.commit()

    return {
        "message": "User membership saved",
        "user_id": user.id
    }


@router.get("/users")
def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):

    users = db.scalars(
        select(User).order_by(User.id).offset(offset).limit(limit)
    ).all()

    return [
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "is_active": user.is_active,
            "platform_role": user.platform_role
        }
        for user in users
    ]


@router.get("/memberships")
def list_memberships(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):

    rows = db.execute(
        select(TeamMembership, User, Team)
        .join(User, User.id == TeamMembership.user_id)
        .join(Team, Team.id == TeamMembership.team_id)
        .order_by(User.id, Team.id)
        .offset(offset)
        .limit(limit)
    ).all()

    return [
        {
            "user_id": user.id,
            "name": user.name,
            "email": user.email,
            "team_id": team.id,
            "team": team.name,
            "organisation_id": team.organisation_id,
            "role": membership.role_id
        }
        for membership, user, team in rows
    ]


@router.patch("/users/{user_id}/status")
def update_account_status(
    user_id: int,
    payload: AccountStatusRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    user = db.get(User, user_id)

    if not user:
        raise HTTPException(404, "User not found")

    if user.platform_role == "admin":
        raise HTTPException(
            403, "Cannot disable platform administrator"
        )

    user.is_active = payload.is_active
    if not user.is_active:
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))

    record_audit(db, admin, "update_status", "user", user_id, details={"is_active": payload.is_active})
    db.commit()

    return {"message": "Account status updated"}


@router.get("/audit")
def audit_history(limit: int = Query(100, ge=1, le=500), before_id: int | None = Query(None, ge=1), db: Session = Depends(get_db)):
    rows = list_audit(db, limit, before_id)
    return [{
        "id": row.id,
        "actor_user_id": row.actor_user_id,
        "organisation_id": row.organisation_id,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "details": row.details,
        "created_at": row.created_at,
    } for row in rows]
