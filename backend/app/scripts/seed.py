"""Create a demo user with six months of realistic sample data.

    python -m app.scripts.seed            # does nothing if the demo user exists
    python -m app.scripts.seed --reset    # deletes the demo user first

Everything goes through the services, so the data obeys the same rules as real input.
"""

import argparse
import random
from datetime import date, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dates import add_months, iter_months, month_end, month_start
from app.db.session import get_session_factory
from app.models import Account, Budget, Category, Entry, RecurringRule, Transaction, User
from app.schemas.account import AccountCreate
from app.schemas.budget import BudgetCreate
from app.schemas.recurring import RecurringRuleCreate
from app.schemas.transaction import EntryCreate, TransactionCreate
from app.schemas.user import UserCreate
from app.services.accounts import AccountService
from app.services.auth import AuthService
from app.services.budgets import BudgetService
from app.services.recurring import RecurringService
from app.services.transactions import TransactionService

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo1234"

# category: (purchases per month, min and max in lira, merchants)
SPENDING = {
    "Groceries": (9, 350, 1_900, ("Migros", "CarrefourSA", "BİM", "A101", "Şok Market")),
    "Transport": (6, 90, 650, ("İstanbulkart", "BiTaksi", "Shell", "Metro İstanbul")),
    "Dining Out": (6, 220, 1_400, ("Kahve Dünyası", "Köfteci Yusuf", "Mado", "Çiya Sofrası")),
    "Shopping": (3, 400, 3_200, ("Trendyol", "Hepsiburada", "LC Waikiki", "Teknosa")),
    "Health": (1, 250, 1_500, ("Eczane", "Diş Kliniği")),
    "Entertainment": (2, 180, 900, ("Paribu Cineverse", "D&R", "Biletix")),
}
UTILITIES = (("Enerjisa", 650, 1_250), ("İGDAŞ", 300, 2_100), ("İSKİ", 180, 390))
BUDGETS = {
    "Groceries": 12_000,
    "Transport": 2_500,
    "Dining Out": 4_000,
    "Shopping": 6_000,
    "Utilities": 3_800,
    "Entertainment": 2_000,
    "Rent": 28_000,
}


class Seeder:
    def __init__(self, session: Session, user_id: int, today: date) -> None:
        self.session = session
        self.user_id = user_id
        self.today = today
        self.start = month_start(add_months(today, -5))
        self.random = random.Random(42)
        self.posting = TransactionService(session)
        self.categories = {
            category.name: category.id
            for category in session.scalars(select(Category).where(Category.user_id == user_id))
        }
        self.accounts: dict[str, int] = {}

    def run(self) -> None:
        self._accounts()
        self._recurring()
        for month in iter_months(self.start, self.today):
            self._month(month)
            self._pay_card(month.replace(day=22))
        self._budgets()
        self.session.commit()

    def _accounts(self) -> None:
        service = AccountService(self.session)
        opening = self.start - timedelta(days=1)
        for name, kind, balance in (
            ("Garanti Checking", "asset", 42_500),
            ("Emergency Fund", "asset", 120_000),
            ("Bonus Card", "liability", 6_800),
        ):
            data = AccountCreate(
                name=name, type=kind, opening_balance_minor=balance * 100, opening_date=opening
            )
            service.create(self.user_id, data)
        rows = self.session.scalars(select(Account).where(Account.user_id == self.user_id)).all()
        # The seeded accounts replace the generic starters.
        for account in rows:
            if account.name in ("Bank Account", "Credit Card"):
                self.session.delete(account)
        self.session.flush()
        self.accounts = {account.name: account.id for account in rows}

    def _recurring(self) -> None:
        service = RecurringService(self.session)
        bank, card = self.accounts["Garanti Checking"], self.accounts["Bonus Card"]
        income, expense = self.accounts["Income"], self.accounts["Expenses"]
        rules = (
            ("Monthly salary", 88_000, bank, income, "Salary", "monthly", 1),
            ("Apartment rent", 28_000, expense, bank, "Rent", "monthly", 3),
            ("Netflix", 290, expense, card, "Entertainment", "monthly", 12),
            (
                "Transfer to emergency fund",
                8_000,
                self.accounts["Emergency Fund"],
                bank,
                None,
                "monthly",
                5,
            ),
            ("Pilates class", 450, expense, card, "Health", "weekly", 6),
        )
        for description, amount, debit, credit, category, frequency, day in rules:
            service.create(
                self.user_id,
                RecurringRuleCreate(
                    description=description,
                    frequency=frequency,
                    amount_minor=amount * 100,
                    debit_account_id=debit,
                    credit_account_id=credit,
                    category_id=self.categories[category] if category else None,
                    start_date=self.start.replace(day=day),
                ),
            )
        service.run(self.user_id, self.today)

    def _month(self, month: date) -> None:
        bank, card = self.accounts["Garanti Checking"], self.accounts["Bonus Card"]
        for category, (times, low, high, merchants) in SPENDING.items():
            for _ in range(times + self.random.randint(-1, 1)):
                source = self.random.choices(
                    (card, bank, self.accounts["Cash"]), weights=(7, 2, 0 if high > 1_400 else 1)
                )[0]
                self._spend(
                    self._day(month), self.random.choice(merchants), source, [(category, low, high)]
                )
        for name, low, high in UTILITIES:
            self._spend(self._day(month, 8, 20), name, bank, [("Utilities", low, high)])
        self._spend(
            self._day(month, 10, 16),
            "Migros (groceries and household)",
            card,
            [("Groceries", 700, 1_600), ("Shopping", 250, 900)],
        )
        self._transfer(month.replace(day=2), "ATM withdrawal", self.accounts["Cash"], bank, 2_000)
        if self.random.random() < 0.5:
            self._freelance(self._day(month, 15, 25))

    def _pay_card(self, day: date) -> None:
        """Settle what the card owed the day before, like a statement paid in full."""
        card = self.accounts["Bonus Card"]
        owed = self.session.scalar(
            select(func.sum(Entry.credit_minor - Entry.debit_minor))
            .join(Entry.transaction)
            .where(Entry.account_id == card, Transaction.date < day)
        )
        if owed:
            bank = self.accounts["Garanti Checking"]
            self._post(
                day,
                "Card payment",
                [
                    EntryCreate(account_id=card, debit_minor=int(owed)),
                    EntryCreate(account_id=bank, credit_minor=int(owed)),
                ],
            )

    def _day(self, month: date, first: int = 1, last: int = 31) -> date:
        return month.replace(day=self.random.randint(first, min(last, month_end(month).day)))

    def _spend(
        self, day: date, description: str, source: int, parts: list[tuple[str, int, int]]
    ) -> None:
        entries = [
            EntryCreate(
                account_id=self.accounts["Expenses"],
                category_id=self.categories[category],
                debit_minor=self.random.randint(low * 100, high * 100),
            )
            for category, low, high in parts
        ]
        total = sum(entry.debit_minor for entry in entries)
        self._post(day, description, [*entries, EntryCreate(account_id=source, credit_minor=total)])

    def _transfer(self, day: date, description: str, debit: int, credit: int, lira: int) -> None:
        self._post(
            day,
            description,
            [
                EntryCreate(account_id=debit, debit_minor=lira * 100),
                EntryCreate(account_id=credit, credit_minor=lira * 100),
            ],
        )

    def _freelance(self, day: date) -> None:
        amount = self.random.randint(60, 180) * 10_000
        income = EntryCreate(
            account_id=self.accounts["Income"],
            category_id=self.categories["Other Income"],
            credit_minor=amount,
        )
        bank = EntryCreate(account_id=self.accounts["Garanti Checking"], debit_minor=amount)
        self._post(day, "Freelance project", [bank, income])

    def _post(self, day: date, description: str, entries: list[EntryCreate]) -> None:
        if day <= self.today:
            data = TransactionCreate(date=day, description=description, entries=entries)
            self.posting.post(self.user_id, data)

    def _budgets(self) -> None:
        service = BudgetService(self.session)
        for month in iter_months(self.start, self.today):
            for category, limit in BUDGETS.items():
                data = BudgetCreate(
                    category_id=self.categories[category], month=month, limit_minor=limit * 100
                )
                service.create(self.user_id, data)


def delete_user(session: Session, user: User) -> None:
    # Children first: accounts and categories are RESTRICTed while entries point at them.
    for model in (Transaction, RecurringRule, Budget, Category, Account):
        session.execute(delete(model).where(model.user_id == user.id))
    session.execute(delete(User).where(User.id == user.id))
    session.commit()
    session.expunge_all()  # bulk deletes leave stale objects behind


def seed(
    session: Session, settings: Settings, today: date | None = None, reset: bool = False
) -> bool:
    """Return True when data was created."""
    existing = session.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing and not reset:
        return False
    if existing:
        delete_user(session, existing)
    user = AuthService(session, settings).register(
        UserCreate(email=DEMO_EMAIL, full_name="Deniz Demir", password=DEMO_PASSWORD)
    )
    Seeder(session, user.id, today or date.today()).run()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the demo user and sample data")
    parser.add_argument("--reset", action="store_true", help="recreate the demo user")
    args = parser.parse_args()
    settings = get_settings()
    if settings.environment == "production":
        parser.error("refusing to create a user with a public password in production")
    with get_session_factory()() as session:
        created = seed(session, settings, reset=args.reset)
    if created:
        print(f"Demo user ready: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    else:
        print(f"{DEMO_EMAIL} already exists; use --reset to recreate it")


if __name__ == "__main__":
    main()
