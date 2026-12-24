"""CSV import: a stateless dry run (preview) and the commit that repeats and saves it."""

import hashlib
from collections import Counter
from datetime import date

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import CsvImportError, InvalidInputError, LedgerError
from app.core.text import fold
from app.models import Account, AccountType, CategoryKind, Transaction
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.csv_import import (
    CsvInspection,
    ImportOptions,
    ImportPreview,
    ImportResult,
    ImportRow,
    RowStatus,
)
from app.schemas.transaction import EntryCreate, TransactionCreate
from app.services import csv_parser
from app.services.transactions import TransactionService


def fingerprint(account_id: int, day: date, amount_minor: int, description: str) -> str:
    key = f"{account_id}|{day.isoformat()}|{amount_minor}|{fold(description)}"
    return hashlib.sha256(key.encode()).hexdigest()


class CsvImportService:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.accounts = AccountRepository(session)
        self.categories = CategoryRepository(session)
        self.transactions = TransactionRepository(session)
        self.posting = TransactionService(session)

    def inspect(self, content: bytes) -> CsvInspection:
        self._check_size(content)
        return csv_parser.inspect(content)

    def preview(self, user_id: int, content: bytes, options: ImportOptions) -> ImportPreview:
        self._check_size(content)
        self._check_accounts(user_id, options)
        rows = self._parse(user_id, content, options)
        self._mark_duplicates(user_id, options, rows)
        counts = Counter(row.status for row in rows)
        return ImportPreview(rows=rows, counts={status: counts[status] for status in RowStatus})

    def commit(self, user_id: int, content: bytes, options: ImportOptions) -> ImportResult:
        """Save every row the preview marks as ready, all or nothing."""
        # Two simultaneous uploads of one file must not both see "no duplicates".
        self.accounts.lock(self.accounts.get(user_id, options.account_id))
        preview = self.preview(user_id, content, options)
        ids = [
            self._post(user_id, options, row).id
            for row in preview.rows
            if row.status == RowStatus.READY
        ]
        self.session.commit()
        return ImportResult(
            imported=len(ids),
            skipped_duplicates=preview.counts[RowStatus.DUPLICATE],
            skipped_errors=preview.counts[RowStatus.ERROR],
            transaction_ids=ids,
        )

    def _check_size(self, content: bytes) -> None:
        if not content.strip():
            raise CsvImportError("The file is empty")
        if len(content) > self.settings.max_import_bytes:
            limit = self.settings.max_import_bytes // 1024
            raise CsvImportError(f"The file is larger than the {limit} KB limit")

    def _check_accounts(self, user_id: int, options: ImportOptions) -> None:
        account = self.accounts.get(user_id, options.account_id)
        income = self.accounts.get(user_id, options.income_account_id)
        expense = self.accounts.get(user_id, options.expense_account_id)
        if account.type not in (AccountType.ASSET, AccountType.LIABILITY):
            raise InvalidInputError(
                "Statements can only be imported into asset or liability accounts"
            )
        if income.type != AccountType.INCOME or expense.type != AccountType.EXPENSE:
            raise InvalidInputError("Counter accounts must be an income and an expense account")
        for other in (income, expense):
            if other.currency != account.currency:
                raise InvalidInputError(f"'{other.name}' is not a {account.currency} account")
        archived: list[Account] = [a for a in (account, income, expense) if a.is_archived]
        if archived:
            raise InvalidInputError(f"Account '{archived[0].name}' is archived")

    def _parse(self, user_id: int, content: bytes, options: ImportOptions) -> list[ImportRow]:
        table = csv_parser.read_rows(csv_parser.decode(content), options.delimiter)
        body = [
            (number, cells)
            for number, cells in enumerate(table, start=1)
            if number > options.header_row + 1 and any(cells)
        ]
        if not body:
            raise CsvImportError("The file has no rows below the header")
        if len(body) > self.settings.max_import_rows:
            raise CsvImportError(f"The file has more than {self.settings.max_import_rows} rows")

        rows = []
        for number, cells in body:
            try:
                parsed = csv_parser.parse_row(cells, options)
                category_id = options.row_categories.get(number)
                if category_id is not None:
                    self._check_category(user_id, category_id, parsed.amount_minor)
            except LedgerError as exc:
                raw = " | ".join(cell for cell in cells if cell)[:255]
                rows.append(
                    ImportRow(
                        row=number, status=RowStatus.ERROR, description=raw, message=exc.message
                    )
                )
                continue
            excluded = number in options.excluded_rows
            rows.append(
                ImportRow(
                    row=number,
                    status=RowStatus.EXCLUDED if excluded else RowStatus.READY,
                    date=parsed.date,
                    description=parsed.description,
                    amount_minor=parsed.amount_minor,
                    category_id=category_id,
                )
            )
        return rows

    def _check_category(self, user_id: int, category_id: int, amount_minor: int) -> None:
        category = self.categories.get(user_id, category_id)
        expected = CategoryKind.INCOME if amount_minor > 0 else CategoryKind.EXPENSE
        if category.kind != expected:
            raise InvalidInputError(f"'{category.name}' is not an {expected} category")

    def _mark_duplicates(self, user_id: int, options: ImportOptions, rows: list[ImportRow]) -> None:
        """Flag rows that already exist on the account.

        Matches are counted rather than tested for existence: two identical coffees on one day
        are both imported the first time, and both flagged the second time.
        """
        dates = [row.date for row in rows if row.date]
        if options.include_duplicates or not dates:
            return
        existing: Counter[str] = Counter()
        for transaction in self.transactions.import_candidates(
            user_id, options.account_id, min(dates), max(dates)
        ):
            existing.update(_fingerprints(transaction, options.account_id))
        for row in rows:
            if row.date is None or row.amount_minor is None:
                continue
            key = fingerprint(options.account_id, row.date, row.amount_minor, row.description)
            if existing[key] > 0:
                existing[key] -= 1
                if row.status == RowStatus.READY:
                    row.status = RowStatus.DUPLICATE
                    row.message = "Already in this account"

    def _post(self, user_id: int, options: ImportOptions, row: ImportRow) -> Transaction:
        assert row.date is not None
        assert row.amount_minor is not None
        amount = abs(row.amount_minor)
        if row.amount_minor > 0:
            entries = [
                EntryCreate(account_id=options.account_id, debit_minor=amount),
                EntryCreate(
                    account_id=options.income_account_id,
                    credit_minor=amount,
                    category_id=row.category_id,
                ),
            ]
        else:
            entries = [
                EntryCreate(
                    account_id=options.expense_account_id,
                    debit_minor=amount,
                    category_id=row.category_id,
                ),
                EntryCreate(account_id=options.account_id, credit_minor=amount),
            ]
        return self.posting.post(
            user_id,
            TransactionCreate(date=row.date, description=row.description, entries=entries),
            import_fingerprint=fingerprint(
                options.account_id, row.date, row.amount_minor, row.description
            ),
        )


def _fingerprints(transaction: Transaction, account_id: int) -> set[str]:
    """What the transaction looks like now, and what it looked like when it was imported."""
    net = sum(
        entry.debit_minor - entry.credit_minor
        for entry in transaction.entries
        if entry.account_id == account_id
    )
    keys = {fingerprint(account_id, transaction.date, net, transaction.description)}
    if transaction.import_fingerprint:
        keys.add(transaction.import_fingerprint)
    return keys
