import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text, update
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import Config, Db, Llm
from app.api.v1 import auth, documents, evaluation, generation, insights, reports, users, validation
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.database.models import EvaluationRun
from app.database.session import get_sessionmaker
from app.services.users import seed_demo_users


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Background evaluations do not survive a restart, so close any left "running"."""
    try:
        with get_sessionmaker()() as db:
            db.execute(update(EvaluationRun).where(EvaluationRun.status == "running")
                       .values(status="failed", error="interrupted by server restart"))
            db.commit()
            if get_settings().seed_demo_users:
                seed_demo_users(db, get_settings())
    except SQLAlchemyError:
        logging.getLogger("app").warning("database not ready; run `alembic upgrade head`")
    yield


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="Trustworthy Generative AI Platform", version="1.0.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","),
                       allow_methods=["GET", "POST", "DELETE"],
                       allow_headers=["Content-Type", "Authorization"])
    register_error_handlers(app)
    for module in (auth, users, generation, validation, documents, insights, evaluation, reports):
        app.include_router(module.router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    def health(db: Db, provider: Llm, settings: Config):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "provider": provider.name, "model": provider.model,
                "simulated": provider.name == "mock"}

    return app


app = create_app()
