"""Domain errors. Services raise these; the API layer turns them into HTTP responses."""


class LedgerError(Exception):
    """Base class for every expected failure."""

    status_code: int = 400
    code: str = "ledger_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(LedgerError):
    status_code = 404
    code = "not_found"

    def __init__(self, resource: str, resource_id: int) -> None:
        super().__init__(f"{resource} {resource_id} was not found")


class ConflictError(LedgerError):
    status_code = 409
    code = "conflict"


class AuthenticationError(LedgerError):
    status_code = 401
    code = "not_authenticated"


class InvalidInputError(LedgerError):
    status_code = 422
    code = "invalid_input"


class UnbalancedTransactionError(InvalidInputError):
    code = "unbalanced_transaction"


class MoneyError(InvalidInputError):
    code = "invalid_money"


class CsvImportError(InvalidInputError):
    code = "invalid_csv"
