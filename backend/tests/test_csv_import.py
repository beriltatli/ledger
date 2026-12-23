from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import CsvImportError, InvalidInputError
from app.models import Transaction
from app.schemas.csv_import import ColumnMapping, ImportOptions, ImportRow
from app.schemas.transaction import TransactionFilters
from app.services import csv_parser
from app.services.csv_import import CsvImportService
from app.services.reports import ReportService
from app.services.transactions import TransactionService
from tests.conftest import Book

STATEMENT = """Tarih;Açıklama;Tutar;Bakiye
05.01.2026;MİGROS ŞİŞLİ;-1.234,56;8.765,44
06.01.2026;MAAŞ ÖDEMESİ;25.000,00;33.765,44
07.01.2026;"KAHVE; ÇAY";-85,5;33.679,94
"""


@pytest.fixture
def service(session: Session, settings: Settings) -> CsvImportService:
    return CsvImportService(session, settings)


def options(book: Book, **overrides: object) -> ImportOptions:
    fields = {
        "account_id": book.bank.id,
        "income_account_id": book.income.id,
        "expense_account_id": book.expense.id,
        "columns": ColumnMapping(date=0, description=1, amount=2),
    } | overrides
    return ImportOptions(**fields)


def statuses(rows: list[ImportRow]) -> list[str]:
    return [row.status.value for row in rows]


class TestInspect:
    def test_turkish_statement(self) -> None:
        result = csv_parser.inspect(STATEMENT.encode())
        assert (result.delimiter, result.header_row) == (";", 0)
        assert result.suggested_columns == {"date": 0, "description": 1, "amount": 2}
        assert result.sample_rows[2][1] == "KAHVE; ÇAY"

    @pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1254"])
    def test_encodings(self, encoding: str) -> None:
        result = csv_parser.inspect(STATEMENT.encode(encoding))
        assert result.columns[:2] == ["Tarih", "Açıklama"]
        assert result.sample_rows[0][1] == "MİGROS ŞİŞLİ"

    def test_preamble_before_the_header(self) -> None:
        content = "Hesap Özeti\nIBAN;TR00\n\n" + STATEMENT
        assert csv_parser.inspect(content.encode()).header_row == 3

    @pytest.mark.parametrize(("delimiter", "amount"), [(",", '"-1,00"'), ("\t", "-1"), ("|", "-1")])
    def test_other_delimiters(self, delimiter: str, amount: str) -> None:
        lines = [["Date", "Description", "Amount"], ["2026-01-01", "Tea", amount]]
        content = "\n".join(delimiter.join(line) for line in lines)
        assert csv_parser.inspect(content.encode()).delimiter == delimiter

    def test_debit_and_credit_columns(self) -> None:
        content = "İşlem Tarihi;Açıklama;Borç;Alacak\n01.01.2026;Çay;5,00;\n"
        assert csv_parser.inspect(content.encode()).suggested_columns == {
            "date": 0,
            "description": 1,
            "money_out": 2,
            "money_in": 3,
        }

    def test_not_a_table(self) -> None:
        with pytest.raises(CsvImportError, match="No table"):
            csv_parser.inspect(b"hello\nworld\n")


@pytest.mark.parametrize(
    ("text", "date_format", "expected"),
    [
        ("05.12.2026", "dd.MM.yyyy", date(2026, 12, 5)),
        ("5.1.2026", "dd.MM.yyyy", date(2026, 1, 5)),
        ("05.12.2026 14:33", "dd.MM.yyyy", date(2026, 12, 5)),
        ("29.02.2028", "dd.MM.yyyy", date(2028, 2, 29)),
        ("05/12/2026", "dd/MM/yyyy", date(2026, 12, 5)),
        ("05/12/2026", "MM/dd/yyyy", date(2026, 5, 12)),
        ("2026-12-05", "yyyy-MM-dd", date(2026, 12, 5)),
    ],
)
def test_parse_date(text: str, date_format: csv_parser.DateFormat, expected: date) -> None:
    assert csv_parser.parse_date(text, date_format) == expected


@pytest.mark.parametrize("text", ["", "  ", "29.02.2026", "2026-12-05", "31.04.2026", "Toplam"])
def test_parse_date_rejects(text: str) -> None:
    with pytest.raises(CsvImportError, match="not a valid date"):
        csv_parser.parse_date(text, "dd.MM.yyyy")


def test_mapping_needs_one_amount_style() -> None:
    for bad in ({}, {"money_in": 2}, {"amount": 2, "money_in": 3, "money_out": 4}):
        with pytest.raises(ValidationError, match="Map either"):
            ColumnMapping(date=0, description=1, **bad)


class TestPreview:
    def test_parses_without_saving(
        self, session: Session, book: Book, service: CsvImportService
    ) -> None:
        preview = service.preview(book.user_id, STATEMENT.encode(), options(book))
        assert [(r.row, r.date, r.amount_minor) for r in preview.rows] == [
            (2, date(2026, 1, 5), -123456),
            (3, date(2026, 1, 6), 2500000),
            (4, date(2026, 1, 7), -8550),
        ]
        assert preview.counts["ready"] == 3
        assert session.scalar(select(func.count()).select_from(Transaction)) == 0

    def test_bad_rows_are_reported_individually(
        self, book: Book, service: CsvImportService
    ) -> None:
        content = (
            "Tarih;Açıklama;Tutar\n"
            "32.01.2026;Bad date;1,00\n"
            "\n"
            "01.01.2026;Bad amount;1.2.3\n"
            "01.01.2026;Short row\n"
            "01.01.2026;;5,00\n"
            "01.01.2026;Nothing;0,00\n"
            "01.01.2026;Good;5,00\n"
            ";;\n"
        )
        preview = service.preview(book.user_id, content.encode(), options(book))
        assert statuses(preview.rows) == ["error"] * 5 + ["ready"]
        messages = " / ".join(row.message or "" for row in preview.rows)
        for part in ("valid date", "valid amount", "column 3 is missing", "empty", "zero"):
            assert part in messages
        assert preview.rows[-1].row == 8

    def test_debit_credit_columns(self, book: Book, service: CsvImportService) -> None:
        content = (
            "T;A;B;C\n"
            "01.01.2026;Out;5,00;\n"
            "01.01.2026;Signed out;-5,00;0,00\n"
            "01.01.2026;In;;7,00\n"
            "01.01.2026;Both;1,00;1,00\n"
        )
        mapping = ColumnMapping(date=0, description=1, money_out=2, money_in=3)
        preview = service.preview(book.user_id, content.encode(), options(book, columns=mapping))
        assert [row.amount_minor for row in preview.rows] == [-500, -500, 700, None]

    def test_inverted_amounts(self, book: Book, service: CsvImportService) -> None:
        preview = service.preview(
            book.user_id,
            STATEMENT.encode(),
            options(book, account_id=book.card.id, invert_amounts=True),
        )
        assert preview.rows[0].amount_minor == 123456

    def test_category_must_fit_the_direction(self, book: Book, service: CsvImportService) -> None:
        chosen = {2: book.food.id, 3: book.food.id}
        preview = service.preview(
            book.user_id, STATEMENT.encode(), options(book, row_categories=chosen)
        )
        assert statuses(preview.rows) == ["ready", "error", "ready"]
        assert preview.rows[0].category_id == book.food.id


class TestDuplicates:
    def test_reimport_is_fully_flagged(self, book: Book, service: CsvImportService) -> None:
        assert service.commit(book.user_id, STATEMENT.encode(), options(book)).imported == 3
        again = service.commit(book.user_id, STATEMENT.encode(), options(book))
        assert (again.imported, again.skipped_duplicates) == (0, 3)

    def test_identical_rows_in_one_file_are_not_duplicates(
        self, book: Book, service: CsvImportService
    ) -> None:
        row = "01.01.2026;Kahve;-50,00\n"
        assert (
            service.commit(book.user_id, ("h;h;h\n" + row * 2).encode(), options(book)).imported
            == 2
        )
        # Next month's overlapping statement has a third, genuinely new, coffee.
        preview = service.preview(book.user_id, ("h;h;h\n" + row * 3).encode(), options(book))
        assert statuses(preview.rows) == ["duplicate", "duplicate", "ready"]

    def test_manual_entry_is_recognised(
        self, session: Session, book: Book, service: CsvImportService
    ) -> None:
        TransactionService(session).create(
            book.user_id, book.spend("2026-01-05", 123456, text="migros  şişli")
        )
        preview = service.preview(book.user_id, STATEMENT.encode(), options(book))
        assert statuses(preview.rows) == ["duplicate", "ready", "ready"]

    def test_edited_import_is_still_recognised(
        self, session: Session, book: Book, service: CsvImportService
    ) -> None:
        ids = service.commit(book.user_id, STATEMENT.encode(), options(book)).transaction_ids
        TransactionService(session).replace(
            book.user_id, ids[0], book.spend("2025-06-01", 123456, book.food, "Groceries")
        )
        preview = service.preview(book.user_id, STATEMENT.encode(), options(book))
        assert statuses(preview.rows) == ["duplicate"] * 3

    def test_other_accounts_do_not_count(self, book: Book, service: CsvImportService) -> None:
        service.commit(book.user_id, STATEMENT.encode(), options(book))
        preview = service.preview(
            book.user_id, STATEMENT.encode(), options(book, account_id=book.card.id)
        )
        assert statuses(preview.rows) == ["ready"] * 3

    def test_override(self, book: Book, service: CsvImportService) -> None:
        service.commit(book.user_id, STATEMENT.encode(), options(book))
        forced = options(book, include_duplicates=True, excluded_rows={3, 4})
        assert service.commit(book.user_id, STATEMENT.encode(), forced).imported == 1


def test_commit_posts_balanced_categorised_entries(
    session: Session, book: Book, service: CsvImportService
) -> None:
    chosen = {2: book.food.id, 3: book.salary.id}
    result = service.commit(
        book.user_id,
        STATEMENT.encode(),
        options(book, row_categories=chosen, excluded_rows={4}),
    )
    assert result.imported == 2
    posting = TransactionService(session)
    spent, earned = (posting.get(book.user_id, i) for i in result.transaction_ids)
    assert [(e.account_name, e.category_name, e.debit_minor) for e in spent.entries] == [
        ("Expenses", "Food", 123456),
        ("Bank", None, 0),
    ]
    assert earned.entries[1].category_name == "Salary"


def test_limits_and_account_checks(book: Book, service: CsvImportService) -> None:
    def rejects(content: bytes, chosen: ImportOptions, match: str) -> None:
        with pytest.raises(InvalidInputError, match=match):
            service.preview(book.user_id, content, chosen)

    data = STATEMENT.encode()
    rejects(b"  \n", options(book), "empty")
    rejects(b"Tarih;A;T\n", options(book), "no rows")
    rejects(b"x" * (service.settings.max_import_bytes + 1), options(book), "larger")
    rejects(data, options(book, account_id=book.income.id), "asset or liability")
    rejects(data, options(book, income_account_id=book.expense.id), "Counter accounts")
    service.settings.max_import_rows = 2
    rejects(data, options(book), "more than 2 rows")


def test_transaction_export_neutralises_formulas(session: Session, book: Book) -> None:
    TransactionService(session).create(
        book.user_id, book.spend("2026-01-05", 123456, book.food, '=HYPERLINK("http://evil")')
    )
    content = ReportService(session).transactions_csv(book.user_id, TransactionFilters())
    assert "'=HYPERLINK" in content
    assert "Expenses,Food,1234.56,0.00,TRY" in content
