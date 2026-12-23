"""Pure functions that turn a bank statement file into rows. No database access."""

import csv
import io
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime

from app.core.errors import CsvImportError
from app.core.money import parse_minor
from app.schemas.csv_import import CsvInspection, DateFormat, Delimiter, ImportOptions

DELIMITERS: tuple[Delimiter, ...] = (";", ",", "\t", "|")
_STRPTIME: dict[DateFormat, str] = {
    "dd.MM.yyyy": "%d.%m.%Y",
    "dd/MM/yyyy": "%d/%m/%Y",
    "yyyy-MM-dd": "%Y-%m-%d",
    "MM/dd/yyyy": "%m/%d/%Y",
}
_ASCII = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")
_COLUMN_KEYWORDS = {
    "date": ("tarih", "date"),
    "description": ("aciklama", "description", "detay", "details", "islem"),
    "amount": ("tutar", "amount", "miktar"),
    "money_out": ("borc", "debit", "cekilen", "money out", "withdrawal"),
    "money_in": ("alacak", "credit", "yatan", "money in", "deposit"),
}


@dataclass(frozen=True)
class ParsedRow:
    date: date
    description: str
    amount_minor: int


def fold(text: str) -> str:
    """Lowercase and strip Turkish diacritics, so 'AÇIKLAMA' and 'açıklama' compare equal."""
    return " ".join(text.translate(_ASCII).lower().split())


def decode(content: bytes) -> str:
    """UTF-8 (with or without BOM), else Windows-1254, the usual encoding of Turkish exports."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1254", errors="replace")


def read_rows(text: str, delimiter: str) -> list[list[str]]:
    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        return [[cell.strip() for cell in row] for row in reader]
    except csv.Error as exc:
        raise CsvImportError(f"The file could not be read as CSV: {exc}") from exc


def inspect(content: bytes, sample_size: int = 5) -> CsvInspection:
    """Guess the delimiter, header row and column roles. The user can override all of them."""
    text = decode(content)
    best: tuple[int, int, Delimiter, list[list[str]]] | None = None
    for delimiter in DELIMITERS:
        rows = read_rows(text, delimiter)
        widths = Counter(len(row) for row in rows if len(row) > 1)
        if not widths:
            continue
        width, frequency = max(widths.items(), key=lambda item: item[0] * item[1])
        # Many consistent, wide rows beat a decimal comma splitting every line in two.
        if best is None or width * frequency > best[0]:
            best = (width * frequency, width, delimiter, rows)
    if best is None:
        raise CsvImportError("No table was found in the file; is it a CSV export?")

    _, width, delimiter, rows = best
    header_row = next(i for i, row in enumerate(rows) if len(row) == width)
    columns = rows[header_row]
    samples = [row for row in rows[header_row + 1 :] if any(row)][:sample_size]
    return CsvInspection(
        delimiter=delimiter,
        header_row=header_row,
        columns=columns,
        sample_rows=samples,
        suggested_columns=_suggest(columns),
    )


def _suggest(columns: list[str]) -> dict[str, int]:
    suggestions: dict[str, int] = {}
    names = [fold(column) for column in columns]
    for role, keywords in _COLUMN_KEYWORDS.items():
        for keyword in keywords:
            match = next(
                (i for i, n in enumerate(names) if keyword in n and i not in suggestions.values()),
                None,
            )
            if match is not None:
                suggestions[role] = match
                break
    if "amount" in suggestions or not {"money_in", "money_out"} <= suggestions.keys():
        suggestions.pop("money_in", None)
        suggestions.pop("money_out", None)
    return suggestions


def parse_date(text: str, date_format: DateFormat) -> date:
    # Some banks append the time: "05.12.2026 14:33".
    day = text.split()[0] if text.split() else ""
    try:
        return datetime.strptime(day, _STRPTIME[date_format]).date()
    except ValueError as exc:
        raise CsvImportError(f"'{text}' is not a valid date (expected {date_format})") from exc


def parse_row(cells: list[str], options: ImportOptions) -> ParsedRow:
    columns = options.columns

    def cell(index: int) -> str:
        if index >= len(cells):
            raise CsvImportError(f"Row has {len(cells)} columns, column {index + 1} is missing")
        return cells[index]

    day = parse_date(cell(columns.date), options.date_format)
    description = " ".join(cell(columns.description).split())[:255]
    if not description:
        raise CsvImportError("Description is empty")

    if columns.amount is not None:
        amount = parse_minor(cell(columns.amount), options.number_format)
    else:
        # The columns carry the direction, so a sign inside them is redundant.
        assert columns.money_in is not None
        assert columns.money_out is not None
        money_in, money_out = (
            abs(parse_minor(value, options.number_format)) if value else 0
            for value in (cell(columns.money_in), cell(columns.money_out))
        )
        if money_in and money_out:
            raise CsvImportError("Row has both money in and money out")
        amount = money_in - money_out
    if amount == 0:
        raise CsvImportError("Amount is zero")
    return ParsedRow(day, description, -amount if options.invert_amounts else amount)
