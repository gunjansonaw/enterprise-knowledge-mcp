from fastapi.testclient import TestClient

from clearance.api import main

client = TestClient(main.app)


def test_healthz_returns_ok_and_a_request_id():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


def test_request_id_is_echoed_back():
    response = client.get("/healthz", headers={"x-request-id": "abc123"})
    assert response.headers["x-request-id"] == "abc123"


def test_readyz_when_the_database_answers(monkeypatch):
    monkeypatch.setattr(main, "ping", lambda: None)
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_readyz_when_the_database_is_down(monkeypatch):
    def broken_ping() -> None:
        raise ConnectionError("no database")

    monkeypatch.setattr(main, "ping", broken_ping)
    response = client.get("/readyz")
    assert response.status_code == 503
