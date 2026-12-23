from pathlib import Path

import pytest
from sqlalchemy import inspect

from alembic import command
from app.db.session import build_engine
from tests.conftest import POSTGRES_URL, alembic_config


@pytest.mark.skipif(POSTGRES_URL is not None, reason="would drop the shared schema")
def test_down_and_up_again(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'roundtrip.db'}"
    config = alembic_config(url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    engine = build_engine(url)
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()
    command.upgrade(config, "head")


def test_models_match_migrations(migrated: Path | None) -> None:
    command.check(alembic_config(POSTGRES_URL or f"sqlite:///{migrated}"))
