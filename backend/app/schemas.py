"""Shapes of the JSON that goes in and out of the API."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

# Lowercased so that Ana@x.com and ana@x.com are the same account.
Email = Annotated[
    str,
    Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254),
    AfterValidator(str.lower),
]


class RegisterRequest(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
