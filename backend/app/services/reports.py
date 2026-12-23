import csv
import io
from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import iter_months, month_end, month_start
from app.core.errors import InvalidInputError
from app.core.money import Currency, Money
from app.models import AccountType
from app.repositories.reports import ReportRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.report import (
    CategorySpending,
    IncomeExpenseReport,
    MonthlyFlow,
    NetWorthPoint,
    NetWorthReport,
    SpendingReport,
)
from app.schemas.transaction import TransactionFilters

MAX_MONTHS = 120
UNCATEGORISED = "Uncategorised"


class ReportService:
    def __init__(self, session: Session) -> None:
        self.reports = ReportRepository(session)
        self.transactions = TransactionRepository(session)

    def income_vs_expense(
        self, user_id: int, first: date, last: date, currency: Currency
    ) -> IncomeExpenseReport:
        _check_months(first, last)
        net = self.reports.monthly_net_debits(
            user_id,
            currency,
            (AccountType.INCOME, AccountType.EXPENSE),
            month_start(first),
            month_end(last),
        )
        months = []
        for month in iter_months(first, last):
            income = -net.get((month, AccountType.INCOME), 0)
            expense = net.get((month, AccountType.EXPENSE), 0)
            months.append(
                MonthlyFlow(
                    month=month,
                    income_minor=income,
                    expense_minor=expense,
                    net_minor=income - expense,
                )
            )
        return IncomeExpenseReport(currency=currency, months=months)

    def spending_by_category(
        self, user_id: int, first: date, last: date, currency: Currency
    ) -> SpendingReport:
        if first > last:
            raise InvalidInputError("The start of the period must not be after its end")
        rows = self.reports.spending_by_category(user_id, currency, first, last)
        categories = [
            CategorySpending(
                category_id=category_id,
                category_name=name or UNCATEGORISED,
                amount_minor=int(amount),
            )
            for category_id, name, amount in rows
            if amount
        ]
        categories.sort(key=lambda item: (-item.amount_minor, item.category_name))
        return SpendingReport(
            currency=currency,
            date_from=first,
            date_to=last,
            total_minor=sum(item.amount_minor for item in categories),
            categories=categories,
        )

    def net_worth(
        self, user_id: int, first: date, last: date, currency: Currency
    ) -> NetWorthReport:
        """Assets minus liabilities at the end of each month."""
        _check_months(first, last)
        net = self.reports.monthly_net_debits(
            user_id,
            currency,
            (AccountType.ASSET, AccountType.LIABILITY),
            None,
            month_end(last),
        )
        start = month_start(first)
        assets = liabilities = 0
        for (month, account_type), amount in net.items():
            if month < start:
                if account_type == AccountType.ASSET:
                    assets += amount
                else:
                    liabilities -= amount
        points = []
        for month in iter_months(first, last):
            assets += net.get((month, AccountType.ASSET), 0)
            liabilities -= net.get((month, AccountType.LIABILITY), 0)
            points.append(
                NetWorthPoint(
                    date=month_end(month),
                    assets_minor=assets,
                    liabilities_minor=liabilities,
                    net_worth_minor=assets - liabilities,
                )
            )
        return NetWorthReport(currency=currency, points=points)

    def income_vs_expense_csv(
        self, user_id: int, first: date, last: date, currency: Currency
    ) -> str:
        report = self.income_vs_expense(user_id, first, last, currency)
        return _to_csv(
            ("month", "income", "expense", "net", "currency"),
            (
                (
                    f"{m.month:%Y-%m}",
                    _plain(m.income_minor),
                    _plain(m.expense_minor),
                    _plain(m.net_minor),
                    currency,
                )
                for m in report.months
            ),
        )

    def spending_by_category_csv(
        self, user_id: int, first: date, last: date, currency: Currency
    ) -> str:
        report = self.spending_by_category(user_id, first, last, currency)
        return _to_csv(
            ("category", "amount", "currency"),
            ((_safe(c.category_name), _plain(c.amount_minor), currency) for c in report.categories),
        )

    def net_worth_csv(self, user_id: int, first: date, last: date, currency: Currency) -> str:
        report = self.net_worth(user_id, first, last, currency)
        return _to_csv(
            ("date", "assets", "liabilities", "net_worth", "currency"),
            (
                (
                    p.date.isoformat(),
                    _plain(p.assets_minor),
                    _plain(p.liabilities_minor),
                    _plain(p.net_worth_minor),
                    currency,
                )
                for p in report.points
            ),
        )

    def transactions_csv(self, user_id: int, filters: TransactionFilters) -> str:
        """One line per entry, so splits survive the round trip."""
        return _to_csv(
            (
                "transaction_id",
                "date",
                "description",
                "account",
                "category",
                "debit",
                "credit",
                "currency",
            ),
            (
                (
                    str(transaction.id),
                    transaction.date.isoformat(),
                    _safe(transaction.description),
                    _safe(entry.account.name),
                    _safe(entry.category.name) if entry.category else "",
                    _plain(entry.debit_minor),
                    _plain(entry.credit_minor),
                    transaction.currency,
                )
                for transaction in self.transactions.all_matching(user_id, filters)
                for entry in transaction.entries
            ),
        )


def _check_months(first: date, last: date) -> None:
    months = (last.year - first.year) * 12 + last.month - first.month + 1
    if months < 1:
        raise InvalidInputError("The start of the period must not be after its end")
    if months > MAX_MONTHS:
        raise InvalidInputError(f"A report can cover at most {MAX_MONTHS} months")


def _plain(minor: int) -> str:
    return Money(minor).to_plain()


def _safe(text: str) -> str:
    """Neutralise spreadsheet formulas hidden in user-controlled text (CSV injection)."""
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _to_csv(header: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()
