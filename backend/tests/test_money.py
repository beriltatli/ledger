import pytest

from app.core.errors import MoneyError
from app.core.money import MAX_AMOUNT_MINOR, Currency, Money, parse_minor


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.234,56", 123456),
        ("1.234.567,89", 123456789),
        ("1234,56", 123456),
        ("1.234", 123400),  # a dot groups thousands in Turkish notation
        ("12,5", 1250),
        ("0,05", 5),
        ("0", 0),
        ("-1.234,56", -123456),
        ("\u22121.234,56", -123456),  # typographic minus
        ("+10,00", 1000),
        ("99,90-", -9990),
        ("(250,00)", -25000),
        ("₺1.234,56", 123456),
        ("-₺5,00", -500),
        ("1.234,56 TL", 123456),
        ("1.234,56 try", 123456),
        ("1.234,56\u00a0TL", 123456),
        ("  42,00  ", 4200),
    ],
)
def test_parse_turkish(text: str, expected: int) -> None:
    assert parse_minor(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"), [("1,234.56", 123456), ("-0.5", -50), ("$12", 1200), ("1,000", 100000)]
)
def test_parse_english(text: str, expected: int) -> None:
    assert parse_minor(text, "en") == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "abc",
        "1,234.56",
        "12.34",
        "1.23,45",
        "1,234",
        "1,2,3",
        "--5",
        "-",
        "5,",
        "()",
        "١٢",
    ],
)
def test_parse_rejects_malformed_or_ambiguous(text: str) -> None:
    with pytest.raises(MoneyError):
        parse_minor(text)


def test_parse_rejects_huge_amounts() -> None:
    assert parse_minor("100.000.000.000,00") == MAX_AMOUNT_MINOR
    with pytest.raises(MoneyError, match="too large"):
        parse_minor("100.000.000.000,01")


@pytest.mark.parametrize("value", [1.5, 1.0, "1", True, None])
def test_only_integers_are_accepted(value: object) -> None:
    with pytest.raises(MoneyError):
        Money(value)  # type: ignore[arg-type]


def test_arithmetic_is_exact() -> None:
    # The classic float failure: 0.1 + 0.2 != 0.3
    assert Money.parse("0,10") + Money.parse("0,20") == Money.parse("0,30")
    assert Money(100) - Money(250) == Money(-150)
    assert -Money(5) == Money(-5)
    assert Money.total([Money(1), Money(2), Money(3)]) == Money(6)
    assert Money.total([]) == Money(0)


def test_comparison() -> None:
    assert Money(1) < Money(2)
    assert Money(2) <= Money(2)
    assert Money(1, Currency.TRY) != Money(1, Currency.USD)


def test_currencies_never_mix() -> None:
    with pytest.raises(MoneyError, match="Cannot combine TRY with USD"):
        Money(1, Currency.TRY) + Money(1, Currency.USD)
    with pytest.raises(MoneyError):
        _ = Money(1, Currency.TRY) < Money(1, Currency.USD)


@pytest.mark.parametrize(
    ("money", "display", "plain"),
    [
        (Money(123456789), "₺1.234.567,89", "1234567.89"),
        (Money(-5), "-₺0,05", "-0.05"),
        (Money(0), "₺0,00", "0.00"),
        (Money(1000, Currency.USD), "$10,00", "10.00"),
    ],
)
def test_formatting(money: Money, display: str, plain: str) -> None:
    assert str(money) == display
    assert money.to_plain() == plain
    assert Money.parse(display, money.currency) == money
