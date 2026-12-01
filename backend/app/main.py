from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.agent_routes import router as agent_router
from app.api.core_routes import router as core_router
from app.api.study_routes import router as study_router
from app.config import BASE_DIR, get_settings
from app.database import SessionLocal, init_db
from app.services.gemini_client import GeminiAPIError, GeminiClientService
from app.services.supabase_client import SupabaseService
from app.tools.context import ensure_default_user


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        ensure_default_user(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="DeadlinePilot AI — Autonomous Task Agents Backend (Team NeuroNova)",
        lifespan=lifespan,
    )

    origins = settings.cors_origin_list
    use_wildcard = "*" in origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[] if use_wildcard else origins,
        allow_origin_regex="https?://.*" if use_wildcard else None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(GeminiAPIError)
    async def gemini_exception_handler(_request: Request, exc: GeminiAPIError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "Gemini API Error",
                "detail": exc.message,
                "recoverable": True,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "detail": str(exc),
            },
        )

    @app.get("/health", tags=["Health"])
    def health():
        db_ok = True
        try:
            db = SessionLocal()
            db.execute(text("SELECT 1"))
            db.close()
        except Exception:
            db_ok = False
        gemini = GeminiClientService()
        supabase = SupabaseService()
        return {
            "status": "ok" if db_ok else "degraded",
            "app": settings.app_name,
            "database": "connected" if db_ok else "error",
            "gemini_configured": gemini.is_configured(),
            "gemini_model": gemini.model,
            "supabase_configured": supabase.is_configured(),
            "supabase_url": supabase.url if supabase.is_configured() else None,
        }

    @app.get("/api/system/supabase", tags=["Health"])
    def supabase_status():
        return SupabaseService().check_health()

    app.include_router(agent_router)
    app.include_router(core_router)
    app.include_router(study_router)

    frontend_dist = (BASE_DIR.parent / "frontend" / "dist").resolve()
    if frontend_dist.is_dir():
        assets_dir = frontend_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_spa_root():
            return FileResponse(str(frontend_dist / "index.html"))

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str):
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API endpoint not found")
            candidate = (frontend_dist / full_path).resolve()
            if candidate.is_file() and frontend_dist in candidate.parents:
                return FileResponse(str(candidate))
            return FileResponse(str(frontend_dist / "index.html"))
    else:
        @app.get("/", include_in_schema=False)
        def api_root():
            return {
                "status": "ok",
                "service": settings.app_name,
                "health": "/health",
                "docs": "/docs",
            }

    return app


app = create_app()
