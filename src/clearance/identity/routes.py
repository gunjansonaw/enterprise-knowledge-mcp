"""`POST /auth/login` and `GET /auth/me`.

Login is a development login with no password: any seeded username gets a token. It exists
so the demo can switch between personas, and must never be exposed beyond localhost.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from clearance.db import get_session
from clearance.identity.deps import get_caller
from clearance.identity.tokens import LIFETIME, issue_token
from clearance.knowledge.models import Employee
from clearance.search.access import Caller

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class Me(BaseModel):
    username: str
    role: str
    team: str


@router.post("/login")
def login(body: LoginRequest, session: Annotated[Session, Depends(get_session)]) -> TokenResponse:
    employee = session.get(Employee, body.username)
    if employee is None or employee.status != "active":
        # Same reply for unknown and inactive users.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="unknown user")
    token = issue_token(employee.id, employee.role, employee.team_id)
    return TokenResponse(access_token=token, expires_in=int(LIFETIME.total_seconds()))


@router.get("/me")
def me(caller: Annotated[Caller, Depends(get_caller)]) -> Me:
    (role,) = caller.roles
    (team,) = caller.groups
    return Me(username=caller.user_id, role=role, team=team)
