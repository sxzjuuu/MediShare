from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from . import distribution_api, governance_api, inventory_api, research, security
from .security import Actor, Db

app = FastAPI(
    title="MediShare", version="0.1.0", description="Synthetic medicine redistribution research prototype."
)

MAX_REQUEST_BYTES = 9 * 1024 * 1024


class RequestBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_REQUEST_BYTES:
                    raise HTTPException(413, "Request exceeds the upload size limit.")
            return message

        await self.app(scope, bounded_receive, send)


app.add_middleware(RequestBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[security.ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def boundaries(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and origin != security.ORIGIN:
        return JSONResponse({"detail": "Request origin is not allowed."}, status_code=403)
    content_length = request.headers.get("content-length")
    if content_length is not None and (
        not content_length.isdecimal() or len(content_length) > 9 or int(content_length) > MAX_REQUEST_BYTES
    ):
        return JSONResponse({"detail": "Request exceeds the upload size limit."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(_request, exc):
    issues = [{"field": ".".join(map(str, error["loc"])), "message": error["msg"]} for error in exc.errors()]
    return JSONResponse(
        {"detail": "Check the highlighted request fields.", "issues": issues}, status_code=422
    )


@app.exception_handler(DBAPIError)
async def database_error(_request, _exc):
    import logging

    logging.getLogger(__name__).warning("A database operation failed.")
    return JSONResponse({"detail": "Database operation failed. Retry or check local setup."}, status_code=503)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready(db: Db):
    version = db.scalar(text("SELECT version_num FROM alembic_version"))
    if version != "0001":
        return JSONResponse({"detail": "Database migrations are required."}, status_code=503)
    return {"status": "ready", "schema": version}


api = APIRouter(prefix="/api/v1")
api.add_api_route("/auth/login", security.login, methods=["POST"])
api.add_api_route("/auth/logout", security.logout, methods=["POST"])


@api.get("/auth/me")
def me(actor: Actor, db: Db):
    return security.public_user(actor, db)


@api.get("/system/config")
def config():
    return {"demo": security.DEMO, "version": "0.1.0"}


for router in (inventory_api.router, distribution_api.router, governance_api.router, research.router):
    api.include_router(router)

app.include_router(api)
