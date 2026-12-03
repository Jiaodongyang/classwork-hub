from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    field_validator,
)


PhoneNumber = Annotated[str, StringConstraints(pattern=r"^1[3-9]\d{9}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=72)]
DisplayName = Annotated[str, StringConstraints(min_length=2, max_length=30)]
UserRole = Literal["teacher", "student"]


class RegisterRequest(BaseModel):
    phone: PhoneNumber
    password: Password
    name: DisplayName
    role: UserRole

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("姓名至少需要 2 个字符")
        return normalized

    @field_validator("password")
    @classmethod
    def require_letters_and_digits(cls, value: str) -> str:
        if not any(char.isalpha() for char in value):
            raise ValueError("密码必须同时包含字母和数字")
        if not any(char.isdigit() for char in value):
            raise ValueError("密码必须同时包含字母和数字")
        return value


class LoginRequest(BaseModel):
    phone: PhoneNumber
    password: Password


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str
    name: str
    role: UserRole
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "classwork-hub"
