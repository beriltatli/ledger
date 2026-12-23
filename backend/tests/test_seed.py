from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.money import Currency
from app.models import Transaction, User
from app.scripts.seed import seed
from app.services.reports import ReportService


def test_seed_is_repeatable(session: Session, settings: Settings) -> None:
    def count() -> int:
        return session.scalar(select(func.count()).select_from(Transaction)) or 0

    today = date(2026, 6, 20)
    assert seed(session, settings, today)
    first = count()
    assert first > 150
    assert not seed(session, settings, today)
    assert seed(session, settings, today, reset=True)
    assert count() == first

    user = session.scalars(select(User)).one()
    report = ReportService(session).income_vs_expense(
        user.id, date(2026, 1, 1), today, Currency.TRY
    )
    assert all(month.income_minor > 0 and month.expense_minor > 0 for month in report.months)
    assert session.scalar(select(func.max(Transaction.date))) <= today
