"""Persona login and JWTs (T204): personas log in; unknown users, tampered tokens and expired
tokens all get 401."""

import base64
import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from clearance.api.main import app
from clearance.config import settings
from clearance.db import get_session
from clearance.identity import InvalidToken, issue_token, verify_token
from clearance.identity.deps import caller_from_token
from clearance.knowledge.models import Role
from clearance.knowledge.seed import seed_database

PERSONAS = [
    ("payments-engineer", "ENGINEER", "payments"),
    ("platform-engineer", "ENGINEER", "platform"),
    ("eng-manager", "MANAGER", "eng-leadership"),
    ("contractor", "VIEWER", "payments"),
]


def tamper(token: str, **changes) -> str:
    """Rewrite the payload but keep the original signature."""
    header, payload, signature = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    claims.update(changes)
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"{header}.{forged}.{signature}"


# --- Tokens --------------------------------------------------------------------------------


def test_a_token_round_trips():
    claims = verify_token(issue_token("payments-engineer", Role.ENGINEER, "payments"))
    assert (claims.username, claims.role, claims.team) == (
        "payments-engineer",
        Role.ENGINEER,
        "payments",
    )


def test_tokens_last_eight_hours():
    now = datetime.now(UTC).replace(microsecond=0)
    claims = verify_token(issue_token("cto", Role.ADMIN, "eng-leadership", now=now))
    assert claims.expires_at == now + timedelta(hours=8)


def test_caller_comes_from_the_token():
    caller = caller_from_token(issue_token("contractor", Role.VIEWER, "payments"))
    assert caller.user_id == "contractor"
    assert caller.roles == frozenset({"VIEWER"})
    assert caller.groups == frozenset({"payments"})


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(
            tamper(issue_token("contractor", Role.VIEWER, "payments"), role="ADMIN"),
            id="tampered-role",
        ),
        pytest.param(
            tamper(issue_token("contractor", Role.VIEWER, "payments"), sub="cto"),
            id="tampered-user",
        ),
        pytest.param(
            issue_token(
                "payments-engineer",
                Role.ENGINEER,
                "payments",
                now=datetime.now(UTC) - timedelta(hours=9),
            ),
            id="expired",
        ),
        pytest.param(
            jwt.encode(
                {
                    "sub": "cto",
                    "role": "ADMIN",
                    "team": "eng-leadership",
                    "iat": 0,
                    "exp": 4102444800,
                },
                "a-different-secret-that-is-long-enough!",
                algorithm="HS256",
            ),
            id="wrong-secret",
        ),
        pytest.param(
            jwt.encode(
                {
                    "sub": "cto",
                    "role": "ADMIN",
                    "team": "eng-leadership",
                    "iat": 0,
                    "exp": 4102444800,
                },
                key=None,
                algorithm="none",
            ),
            id="alg-none",
        ),
        pytest.param(
            jwt.encode(
                {"sub": "cto", "iat": 0, "exp": 4102444800}, settings.jwt_secret, algorithm="HS256"
            ),
            id="missing-claims",
        ),
        pytest.param(
            jwt.encode(
                {
                    "sub": "cto",
                    "role": "ROOT",
                    "team": "eng-leadership",
                    "iat": 0,
                    "exp": 4102444800,
                },
                settings.jwt_secret,
                algorithm="HS256",
            ),
            id="unknown-role",
        ),
        pytest.param("not-a-token", id="garbage"),
    ],
)
def test_bad_tokens_are_rejected(token):
    with pytest.raises(InvalidToken):
        verify_token(token)


# --- Routes --------------------------------------------------------------------------------


@pytest.fixture
def client(db):
    seed_database(db, 42)
    app.dependency_overrides[get_session] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.db
@pytest.mark.parametrize(("username", "role", "team"), PERSONAS)
def test_each_persona_can_log_in(client, username, role, team):
    response = client.post("/auth/login", json={"username": username})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 8 * 3600

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json() == {"username": username, "role": role, "team": team}


@pytest.mark.db
@pytest.mark.parametrize("username", ["nobody", "PAYMENTS-ENGINEER", "payments-engineer "])
def test_unknown_users_get_401(client, username):
    response = client.post("/auth/login", json={"username": username})
    assert response.status_code == 401


@pytest.mark.db
def test_login_rejects_an_empty_username(client):
    assert client.post("/auth/login", json={"username": ""}).status_code == 422


def test_me_without_a_token_gets_401():
    response = TestClient(app).get("/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token",
    [
        tamper(issue_token("contractor", Role.VIEWER, "payments"), role="ADMIN"),
        issue_token(
            "payments-engineer",
            Role.ENGINEER,
            "payments",
            now=datetime.now(UTC) - timedelta(hours=9),
        ),
    ],
    ids=["tampered", "expired"],
)
def test_me_with_a_bad_token_gets_401(token):
    response = TestClient(app).get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
