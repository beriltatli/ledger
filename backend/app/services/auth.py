from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    hash_password,
    read_access_token,
    verify_password,
)
from app.models import Account, AccountType, Category, CategoryKind, User
from app.repositories.users import UserRepository
from app.schemas.user import Token, UserCreate, UserRead

STARTER_ACCOUNTS = (
    ("Cash", AccountType.ASSET),
    ("Bank Account", AccountType.ASSET),
    ("Credit Card", AccountType.LIABILITY),
    ("Income", AccountType.INCOME),
    ("Expenses", AccountType.EXPENSE),
    ("Opening Balances", AccountType.EQUITY),
)
STARTER_CATEGORIES = (
    ("Salary", CategoryKind.INCOME),
    ("Other Income", CategoryKind.INCOME),
    ("Groceries", CategoryKind.EXPENSE),
    ("Rent", CategoryKind.EXPENSE),
    ("Utilities", CategoryKind.EXPENSE),
    ("Transport", CategoryKind.EXPENSE),
    ("Dining Out", CategoryKind.EXPENSE),
    ("Health", CategoryKind.EXPENSE),
    ("Entertainment", CategoryKind.EXPENSE),
    ("Shopping", CategoryKind.EXPENSE),
)


class AuthService:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)

    def register(self, data: UserCreate) -> UserRead:
        """Create a user together with a starter chart of accounts and categories."""
        taken = ConflictError("An account with this email already exists")
        if self.users.get_by_email(data.email):
            raise taken
        try:
            user = self.users.add(
                User(
                    email=data.email,
                    full_name=data.full_name,
                    password_hash=hash_password(data.password),
                )
            )
        except IntegrityError as exc:  # lost a race with an identical registration
            self.session.rollback()
            raise taken from exc
        self.session.add_all(
            Account(user_id=user.id, name=name, type=kind) for name, kind in STARTER_ACCOUNTS
        )
        self.session.add_all(
            Category(user_id=user.id, name=name, kind=kind) for name, kind in STARTER_CATEGORIES
        )
        self.session.commit()
        return UserRead.model_validate(user)

    def login(self, email: str, password: str) -> Token:
        user = self.users.get_by_email(email.strip().lower())
        if not verify_password(password, user.password_hash if user else None) or user is None:
            raise AuthenticationError("Incorrect email or password")
        return Token(access_token=create_access_token(user.id, self.settings))

    def authenticate(self, token: str) -> User:
        user = self.users.get(read_access_token(token, self.settings))
        if user is None:
            raise AuthenticationError("Invalid access token")
        return user
