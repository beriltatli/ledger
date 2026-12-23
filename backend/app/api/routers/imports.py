from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import Json

from app.api.deps import CurrentUser, ImportServiceDep, SettingsDep
from app.schemas.csv_import import CsvInspection, ImportOptions, ImportPreview, ImportResult

router = APIRouter(prefix="/imports/csv", tags=["csv import"])

Upload = Annotated[UploadFile, File(description="Bank statement, UTF-8 or Windows-1254")]
Options = Annotated[Json[ImportOptions], Form(description="`ImportOptions` as a JSON string")]


def _read(file: UploadFile, limit: int) -> bytes:
    # One byte over the limit is enough for the service to reject the file.
    return file.file.read(limit + 1)


@router.post("/inspect")
def inspect_csv(
    file: Upload, _user: CurrentUser, service: ImportServiceDep, settings: SettingsDep
) -> CsvInspection:
    """Detect the delimiter, header and columns, and suggest a mapping."""
    return service.inspect(_read(file, settings.max_import_bytes))


@router.post("/preview")
def preview_csv(
    file: Upload,
    options: Options,
    user: CurrentUser,
    service: ImportServiceDep,
    settings: SettingsDep,
) -> ImportPreview:
    """Dry run: parse every row and flag errors and duplicates. Nothing is saved."""
    return service.preview(user.id, _read(file, settings.max_import_bytes), options)


@router.post("/commit")
def commit_csv(
    file: Upload,
    options: Options,
    user: CurrentUser,
    service: ImportServiceDep,
    settings: SettingsDep,
) -> ImportResult:
    """Import the rows the preview reports as ready."""
    return service.commit(user.id, _read(file, settings.max_import_bytes), options)
