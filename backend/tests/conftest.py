"""Fixtures. The schema comes from the real Alembic migrations, not ``create_all``.

By default each test gets its own copy of a migrated SQLite file. Set ``TEST_DATABASE_URL`` to a
PostgreSQL URL to run the same suite there; tables are truncated between tests.
"""

import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import Settings, get_settings
from app.db.session import build_engine, get_session
from app.main import app
from app.models import Account, AccountType, Base, Category, CategoryKind, User
from app.schemas.transaction import EntryCreate, TransactionCreate

POSTGRES_URL = os.environ.get("TEST_DATABASE_URL") or None
BACKEND = Path(__file__).parent.parent


def alembic_config(url: str) -> Config:
    config = Config(BACKEND / "alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def migrated(tmp_path_factory: pytest.TempPathFactory) -> Path | None:
    if POSTGRES_URL:
        command.upgrade(alembic_config(POSTGRES_URL), "head")
        return None
    path = tmp_path_factory.mktemp("db") / "template.db"
    command.upgrade(alembic_config(f"sqlite:///{path}"), "head")
    return path


@pytest.fixture
def engine(migrated: Path | None, tmp_path: Path) -> Iterator[Engine]:
    if migrated is None:
        assert POSTGRES_URL
        engine = build_engine(POSTGRES_URL)
        tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
        with engine.begin() as connection:
            connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    else:
        path = tmp_path / "test.db"
        shutil.copy(migrated, path)
        engine = build_engine(f"sqlite:///{path}")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, environment="test", jwt_secret="t" * 40)


@pytest.fixture
def client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
    factory = sessionmaker(engine, expire_on_commit=False)

    def override() -> Iterator[Session]:
        with factory() as session:
            yield session

    app.dependency_overrides = {get_session: override, get_settings: lambda: settings}
    yield TestClient(app)
    app.dependency_overrides = {}


@pytest.fixture
def register(client: TestClient) -> Callable[[str], dict[str, str]]:
    """Register a user and return their authorization headers."""

    def _register(email: str) -> dict[str, str]:
        password = "correct horse"
        body = {"email": email, "full_name": "Test User", "password": password}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201
        form = {"username": email, "password": password}
        token = client.post("/api/v1/auth/login", data=form).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _register


class Book:
    """A user with one account of each type, for service-level tests."""

    def __init__(self, session: Session, email: str = "ada@example.com") -> None:
        self.user = User(email=email, full_name="Ada", password_hash="x")
        session.add(self.user)
        session.flush()
        self.user_id = self.user.id

        def account(name: str, kind: AccountType) -> Account:
            item = Account(user_id=self.user_id, name=name, type=kind)
            session.add(item)
            return item

        def category(name: str, kind: CategoryKind) -> Category:
            item = Category(user_id=self.user_id, name=name, kind=kind)
            session.add(item)
            return item

        self.bank = account("Bank", AccountType.ASSET)
        self.card = account("Card", AccountType.LIABILITY)
        self.income = account("Income", AccountType.INCOME)
        self.expense = account("Expenses", AccountType.EXPENSE)
        self.equity = account("Equity", AccountType.EQUITY)
        self.salary = category("Salary", CategoryKind.INCOME)
        self.food = category("Food", CategoryKind.EXPENSE)
        self.rent = category("Rent", CategoryKind.EXPENSE)
        session.commit()

    def spend(
        self, day: str, amount: int, category: Category | None = None, text: str = "Purchase"
    ) -> TransactionCreate:
        return self.transfer(day, amount, self.expense, self.bank, category, text)

    def earn(self, day: str, amount: int, text: str = "Pay") -> TransactionCreate:
        return TransactionCreate(
            date=day,
            description=text,
            entries=[
                EntryCreate(account_id=self.bank.id, debit_minor=amount),
                EntryCreate(
                    account_id=self.income.id, credit_minor=amount, category_id=self.salary.id
                ),
            ],
        )

    @staticmethod
    def transfer(
        day: str,
        amount: int,
        debit: Account,
        credit: Account,
        category: Category | None = None,
        text: str = "Transfer",
    ) -> TransactionCreate:
        return TransactionCreate(
            date=day,
            description=text,
            entries=[
                EntryCreate(
                    account_id=debit.id,
                    debit_minor=amount,
                    category_id=category.id if category else None,
                ),
                EntryCreate(account_id=credit.id, credit_minor=amount),
            ],
        )


@pytest.fixture
def book(session: Session) -> Book:
    return Book(session)
