from alembic import context
from app.core.config import get_settings
from app.db.session import build_engine
from app.models import Base


def include_name(name: str | None, type_: str, _parents: object) -> bool:
    """Hide the SQLite-only balance guard tables from autogenerate."""
    return not (type_ == "table" and (name or "").startswith("_guard_"))


def run_migrations() -> None:
    # Tests pass their own URL; everything else uses the application settings.
    url = context.config.get_main_option("sqlalchemy.url") or get_settings().database_url
    if context.is_offline_mode():
        context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = build_engine(url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_as_batch=True,
            include_name=include_name,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
