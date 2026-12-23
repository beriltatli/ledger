"""One error format for the whole API: ``{"code": ..., "detail": ...}``."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.errors import LedgerError
from app.schemas.common import ErrorResponse

logger = logging.getLogger("ledger")

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing, invalid or expired token"},
    404: {"model": ErrorResponse, "description": "Not found, or owned by another user"},
    409: {"model": ErrorResponse, "description": "Conflicts with existing data"},
    422: {"model": ErrorResponse, "description": "Invalid input"},
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(LedgerError)
    def ledger_error(_request: Request, exc: LedgerError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return _response(exc.status_code, exc.code, exc.message, headers)

    @app.exception_handler(RequestValidationError)
    def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = []
        for error in exc.errors():
            # Drop the leading "body"/"query"; users care about the field.
            field = ".".join(str(part) for part in error["loc"][1:])
            message = error["msg"].removeprefix("Value error, ")
            problems.append(f"{field}: {message}" if field else message)
        return _response(422, "validation_error", "; ".join(problems))

    @app.exception_handler(IntegrityError)
    def integrity_error(_request: Request, exc: IntegrityError) -> JSONResponse:
        # Services check first; reaching this means a race or a bug, and the database held.
        logger.warning("Rejected by a database constraint: %s", exc.orig)
        return _response(409, "conflict", "The change conflicts with existing data")


def _response(
    status: int, code: str, detail: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse({"code": code, "detail": detail}, status_code=status, headers=headers)
