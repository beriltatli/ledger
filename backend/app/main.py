from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import SessionDep
from app.api.errors import ERROR_RESPONSES, register_error_handlers
from app.api.routers import (
    accounts,
    auth,
    budgets,
    categories,
    imports,
    recurring,
    reports,
    transactions,
)
from app.core.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(
        title="Ledger API",
        version="0.1.0",
        description=(
            "Personal finance on double-entry bookkeeping. "
            "All amounts are integers in minor units (kuruş, cents)."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_error_handlers(app)

    api = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)
    for module in (
        auth,
        accounts,
        categories,
        transactions,
        budgets,
        recurring,
        imports,
        reports,
    ):
        api.include_router(module.router)
    app.include_router(api)

    @app.get("/health", tags=["health"])
    def health(session: SessionDep) -> dict[str, str]:
        """Liveness and database connectivity."""
        session.connection().exec_driver_sql("SELECT 1")
        return {"status": "ok"}

    return app


app = create_app()
