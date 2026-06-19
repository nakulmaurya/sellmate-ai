from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db.client import check_database, close_pool
from middleware.logging import RequestLoggingMiddleware, configure_logging
from routers.admin import router as admin_router
from routers.auth import router as auth_router
from routers.conversations import router as conversations_router
from routers.dashboard import router as dashboard_router
from routers.instagram import router as instagram_router
from routers.products import router as products_router
from routers.whatsapp import router as whatsapp_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.log_level)
    yield
    await close_pool()


def create_app() -> FastAPI:
    app = FastAPI(title="SellMate AI", version="0.1.0", lifespan=lifespan)

    if settings.dashboard_url:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[str(settings.dashboard_url).rstrip("/")],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_middleware(RequestLoggingMiddleware)
    app.include_router(admin_router)
    app.include_router(auth_router)
    app.include_router(conversations_router)
    app.include_router(dashboard_router)
    app.include_router(products_router)
    app.include_router(whatsapp_router)
    app.include_router(instagram_router)

    @app.get("/health")
    async def health() -> dict:
        if not settings.database_url:
            return {"status": "ok", "db": "not_configured"}

        try:
            await check_database()
        except Exception as exc:
            raise HTTPException(status_code=503, detail="DB unavailable") from exc

        return {"status": "ok", "db": "ok"}

    return app


app = create_app()
