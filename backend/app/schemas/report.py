import datetime as dt

from pydantic import BaseModel

from app.core.money import Currency


class MonthlyFlow(BaseModel):
    month: dt.date
    income_minor: int
    expense_minor: int
    net_minor: int


class IncomeExpenseReport(BaseModel):
    currency: Currency
    months: list[MonthlyFlow]


class CategorySpending(BaseModel):
    category_id: int | None
    category_name: str
    amount_minor: int


class SpendingReport(BaseModel):
    currency: Currency
    date_from: dt.date
    date_to: dt.date
    total_minor: int
    categories: list[CategorySpending]


class NetWorthPoint(BaseModel):
    date: dt.date
    assets_minor: int
    liabilities_minor: int
    net_worth_minor: int


class NetWorthReport(BaseModel):
    currency: Currency
    points: list[NetWorthPoint]
