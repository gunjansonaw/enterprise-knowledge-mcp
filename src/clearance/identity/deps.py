"""FastAPI dependency that turns a bearer token into a `Caller`."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from clearance.identity.tokens import InvalidToken, verify_token
from clearance.search.access import Caller

_bearer = HTTPBearer(auto_error=False)

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def caller_from_token(token: str) -> Caller:
    """Build a Caller from a token, or raise InvalidToken."""
    claims = verify_token(token)
    return Caller(
        user_id=claims.username,
        roles=frozenset({claims.role.value}),
        groups=frozenset({claims.team}),
    )


def get_caller(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Caller:
    """The verified caller. Every route that returns records depends on this."""
    if credentials is None:
        raise UNAUTHORIZED
    try:
        return caller_from_token(credentials.credentials)
    except InvalidToken:
        raise UNAUTHORIZED from None
