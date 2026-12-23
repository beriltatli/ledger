from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AuthenticationError
from app.db.session import get_session
from app.models import User
from app.schemas.common import PageParams
from app.services.accounts import AccountService
from app.services.auth import AuthService
from app.services.budgets import BudgetService
from app.services.categories import CategoryService
from app.services.csv_import import CsvImportService
from app.services.recurring import RecurringService
from app.services.reports import ReportService
from app.services.transactions import TransactionService

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
# auto_error=False: missing tokens go through our own error format.
_bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    return AuthService(session, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_current_user(
    token: Annotated[str | None, Depends(_bearer)], service: AuthServiceDep
) -> User:
    if token is None:
        raise AuthenticationError("Not authenticated")
    return service.authenticate(token)


def get_account_service(session: SessionDep) -> AccountService:
    return AccountService(session)


def get_category_service(session: SessionDep) -> CategoryService:
    return CategoryService(session)


def get_transaction_service(session: SessionDep) -> TransactionService:
    return TransactionService(session)


def get_budget_service(session: SessionDep) -> BudgetService:
    return BudgetService(session)


def get_recurring_service(session: SessionDep) -> RecurringService:
    return RecurringService(session)


def get_report_service(session: SessionDep) -> ReportService:
    return ReportService(session)


def get_import_service(session: SessionDep, settings: SettingsDep) -> CsvImportService:
    return CsvImportService(session, settings)


CurrentUser = Annotated[User, Depends(get_current_user)]
PageDep = Annotated[PageParams, Query()]
AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
TransactionServiceDep = Annotated[TransactionService, Depends(get_transaction_service)]
BudgetServiceDep = Annotated[BudgetService, Depends(get_budget_service)]
RecurringServiceDep = Annotated[RecurringService, Depends(get_recurring_service)]
ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
ImportServiceDep = Annotated[CsvImportService, Depends(get_import_service)]
