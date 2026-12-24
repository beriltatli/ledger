from collections.abc import Iterator
from datetime import date, timedelta
from itertools import count

from sqlalchemy.orm import Session

from app.core.dates import add_months
from app.core.errors import InvalidInputError, LedgerError
from app.models import Frequency, RecurringRule
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.recurring import RecurringRepository
from app.schemas.common import Page, PageParams
from app.schemas.recurring import (
    RecurringRuleCreate,
    RecurringRuleRead,
    RecurringRuleUpdate,
    RecurringRunResult,
    SkippedRule,
)
from app.schemas.transaction import EntryCreate, TransactionCreate
from app.services.transactions import TransactionService

# A mistyped year (0206 for 2026) would otherwise generate tens of thousands of transactions.
MAX_YEARS_BACK = 10


def occurrences(rule: RecurringRule) -> Iterator[date]:
    """Dates not generated yet, in order. Unbounded when the rule has no end date.

    Each date is derived from the start date, so a rule starting on 31 January yields
    28 February and then 31 March, rather than drifting to the 28th for good.
    """
    for step in count():
        if rule.frequency == Frequency.WEEKLY:
            day = rule.start_date + timedelta(weeks=step)
        else:
            day = add_months(rule.start_date, step)
        if rule.end_date and day > rule.end_date:
            return
        if rule.generated_through is None or day > rule.generated_through:
            yield day


class RecurringService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.rules = RecurringRepository(session)
        self.accounts = AccountRepository(session)
        self.categories = CategoryRepository(session)
        self.transactions = TransactionService(session)

    def list_page(
        self, user_id: int, params: PageParams, sort: str = "description"
    ) -> Page[RecurringRuleRead]:
        items, total = self.rules.list_page(user_id, params, sort)
        return Page(
            items=[_to_read(item) for item in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get(self, user_id: int, rule_id: int) -> RecurringRuleRead:
        return _to_read(self.rules.get(user_id, rule_id))

    def create(self, user_id: int, data: RecurringRuleCreate) -> RecurringRuleRead:
        if data.start_date < add_months(date.today(), -12 * MAX_YEARS_BACK):
            raise InvalidInputError(f"start_date must be within the last {MAX_YEARS_BACK} years")
        rule = RecurringRule(user_id=user_id, is_active=True, **data.model_dump())
        # Fail now rather than on the first run.
        self.transactions.validate_entries(user_id, self._entries(rule))
        self.rules.add(rule)
        self.session.commit()
        return _to_read(rule)

    def update(self, user_id: int, rule_id: int, data: RecurringRuleUpdate) -> RecurringRuleRead:
        rule = self.rules.get(user_id, rule_id)
        changes = data.model_dump(exclude_unset=True)
        # Only end_date may be cleared; null means "unchanged" for the other fields.
        changes = {k: v for k, v in changes.items() if v is not None or k == "end_date"}
        if changes.get("end_date") and changes["end_date"] < rule.start_date:
            raise InvalidInputError("end_date must not be before start_date")
        if changes.get("is_active") and not rule.is_active:
            # Occurrences that fell inside the pause are skipped, not back-filled.
            yesterday = date.today() - timedelta(days=1)
            rule.generated_through = max(rule.generated_through or yesterday, yesterday)
        for field, value in changes.items():
            setattr(rule, field, value)
        self.session.commit()
        return _to_read(rule)

    def delete(self, user_id: int, rule_id: int) -> None:
        """Remove the rule. Transactions it generated are kept."""
        self.rules.delete(self.rules.get(user_id, rule_id))
        self.session.commit()

    def run(self, user_id: int, as_of: date | None = None) -> RecurringRunResult:
        """Post every occurrence due up to ``as_of``. Running it again creates nothing new."""
        today = date.today()
        as_of = as_of or today
        if as_of > today:
            raise InvalidInputError("as_of must not be in the future")

        created: list[int] = []
        skipped: list[SkippedRule] = []
        for rule in self.rules.lock_active(user_id):
            try:
                # A savepoint per rule: one broken rule does not block the others.
                with self.session.begin_nested():
                    created.extend(self._generate(rule, as_of))
            except LedgerError as exc:
                skipped.append(SkippedRule(rule_id=rule.id, reason=exc.message))
        self.session.commit()
        return RecurringRunResult(as_of=as_of, created_transaction_ids=created, skipped=skipped)

    def _generate(self, rule: RecurringRule, as_of: date) -> list[int]:
        ids: list[int] = []
        for day in occurrences(rule):
            if day > as_of:
                break
            transaction = self.transactions.post(
                rule.user_id,
                TransactionCreate(
                    date=day, description=rule.description, entries=self._entries(rule)
                ),
                recurring_rule_id=rule.id,
                occurrence_date=day,
            )
            ids.append(transaction.id)
        rule.generated_through = max(rule.generated_through or as_of, as_of)
        return ids

    def _entries(self, rule: RecurringRule) -> list[EntryCreate]:
        debit = EntryCreate(account_id=rule.debit_account_id, debit_minor=rule.amount_minor)
        credit = EntryCreate(account_id=rule.credit_account_id, credit_minor=rule.amount_minor)
        if rule.category_id is not None:
            # The category belongs on the income or expense leg, whichever matches its kind.
            category = self.categories.get(rule.user_id, rule.category_id)
            credit_account = self.accounts.get(rule.user_id, rule.credit_account_id)
            leg = credit if credit_account.type.value == category.kind.value else debit
            leg.category_id = category.id
        return [debit, credit]


def _to_read(rule: RecurringRule) -> RecurringRuleRead:
    return RecurringRuleRead(
        id=rule.id,
        description=rule.description,
        frequency=rule.frequency,
        amount_minor=rule.amount_minor,
        debit_account_id=rule.debit_account_id,
        credit_account_id=rule.credit_account_id,
        category_id=rule.category_id,
        start_date=rule.start_date,
        end_date=rule.end_date,
        is_active=rule.is_active,
        next_date=next(occurrences(rule), None) if rule.is_active else None,
    )
