"""HS256 JWTs for the seeded personas: issue on login, verify on every request.

A token carries `sub` (the username), `role` and `team`, and is valid for 8 hours. Nothing
else in the system accepts identity from anywhere but a token this module verified.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from clearance.config import settings
from clearance.knowledge.models import Role

ALGORITHM = "HS256"
LIFETIME = timedelta(hours=8)
REQUIRED_CLAIMS = ["sub", "role", "team", "iat", "exp"]


class InvalidToken(Exception):
    """The token is missing, malformed, tampered with, expired or makes no sense."""


@dataclass(frozen=True)
class Claims:
    username: str
    role: Role
    team: str
    expires_at: datetime


def issue_token(username: str, role: Role, team: str, *, now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    payload = {
        "sub": username,
        "role": role.value,
        "team": team,
        "iat": issued,
        "exp": issued + LIFETIME,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def verify_token(token: str) -> Claims:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],  # never trust the token's own "alg" header
            options={"require": REQUIRED_CLAIMS},
        )
    except jwt.PyJWTError as exc:
        raise InvalidToken(str(exc)) from exc

    username, role, team = payload["sub"], payload["role"], payload["team"]
    if not all(isinstance(v, str) and v for v in (username, role, team)):
        raise InvalidToken("sub, role and team must be non-empty strings")
    try:
        parsed_role = Role(role)
    except ValueError as exc:
        raise InvalidToken(f"unknown role {role!r}") from exc
    return Claims(
        username=username,
        role=parsed_role,
        team=team,
        expires_at=datetime.fromtimestamp(payload["exp"], UTC),
    )
