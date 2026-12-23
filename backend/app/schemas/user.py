from typing import Annotated, Literal

from pydantic import AfterValidator, EmailStr, Field

from app.schemas.common import InputModel, OrmModel, text

# Emails are compared case-insensitively.
Email = Annotated[EmailStr, AfterValidator(str.lower)]


class UserCreate(InputModel):
    email: Email
    full_name: Annotated[str, text(120)]
    password: str = Field(min_length=8, max_length=128)


class UserRead(OrmModel):
    id: int
    email: str
    full_name: str


class Token(OrmModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
