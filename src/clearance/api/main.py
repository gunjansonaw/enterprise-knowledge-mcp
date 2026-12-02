"""FastAPI app: health, readiness, request IDs and the feature routers."""

import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from clearance import __version__
from clearance.db import ping
from clearance.identity.routes import router as auth_router

app = FastAPI(title="Clearance", version=__version__)
app.include_router(auth_router)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness: the database answers."""
    try:
        ping()
    except Exception:
        return JSONResponse(status_code=503, content={"status": "database unavailable"})
    return JSONResponse(content={"status": "ready"})
