from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.api.routers import auth, crm_sync, dossiers
from src.config import settings
from src.infrastructure.database.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.environment.lower() == "development" or settings.debug:
        try:
            await init_db()
        except Exception as ex:
            print(f"[Warning] Failed to auto-create DB tables: {ex}")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Admissions Document Extraction and Processing Service (Python Port)",
        lifespan=lifespan,
        docs_url="/docs" if settings.swagger_enable else None,
        redoc_url="/redoc" if settings.swagger_enable else None,
        openapi_url="/openapi.json" if settings.swagger_enable else None,
    )

    cors_origins = [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    elif settings.environment.lower() == "development" or settings.debug:
        app.add_middleware(
            CORSMiddleware,
            allow_origin_regex=".*",
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    else:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.get("/healthz", tags=["health"])
    async def healthz():
        return {"status": "ok"}

    app.include_router(dossiers.router)
    app.include_router(crm_sync.router)
    app.include_router(auth.router)

    return app


app = create_app()
