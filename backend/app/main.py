from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import text
from app.database import get_engine
from app.api.auth import router as auth_router
from app.api.admin import router as admin_router

from app.api.integrations import router as integrations_router

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import (
    request_validation_exception_handler
)
from fastapi.responses import JSONResponse
from app.api.sync import router as sync_router
from app.api.access import router as access_router
from app.api.workspace import router as workspace_router
from app.api.webhooks import router as webhooks_router


app = FastAPI(
    title="DataHub API",
    description="Multi-tenant workplace data integration platform",
    version="0.1.0"
)

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


@app.middleware("http")
async def prevent_api_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["CDN-Cache-Control"] = "no-store"
        response.headers["Vercel-CDN-Cache-Control"] = "no-store"
    return response


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "DataHub",
        "version": "0.1.0"
    }

@app.get("/api/health/db", tags=["Health"])
def database_health():
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(integrations_router)
app.include_router(sync_router)
app.include_router(access_router)
app.include_router(workspace_router)
app.include_router(webhooks_router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError
):

    if request.url.path.startswith(
        "/api/admin/integrations"
    ):
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Invalid integration configuration"
            }
        )

    return await request_validation_exception_handler(
        request,
        exc
    )


# Keep this route after all API routes.
@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str):

    # Unknown API routes must return 404, not React HTML.
    if path == "api" or path.startswith("api/"):
        raise HTTPException(status_code=404)

    if not STATIC_DIR.exists():
        raise HTTPException(
            status_code=404,
            detail="Frontend build not available"
        )

    root = STATIC_DIR.resolve()
    requested_file = (root / path).resolve()

    # Prevent accessing files outside the frontend directory.
    if not requested_file.is_relative_to(root):
        raise HTTPException(status_code=404)

    if requested_file.is_file():
        return FileResponse(requested_file)

    if path.startswith("assets/"):
        raise HTTPException(status_code=404)

    index_file = root / "index.html"

    if index_file.is_file():
        return FileResponse(
            index_file,
            headers={"Cache-Control": "no-cache"}
        )

    raise HTTPException(status_code=404)
