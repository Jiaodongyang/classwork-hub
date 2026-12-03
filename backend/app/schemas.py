from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)


PhoneNumber = Annotated[str, StringConstraints(pattern=r"^1[3-9]\d{9}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=72)]
DisplayName = Annotated[str, StringConstraints(min_length=2, max_length=30)]
UserRole = Literal["teacher", "student"]
ClassName = Annotated[str, StringConstraints(min_length=2, max_length=80)]
SubjectName = Annotated[str, StringConstraints(min_length=2, max_length=40)]
GradeName = Annotated[str, StringConstraints(min_length=2, max_length=40)]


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


class ClassCreateRequest(BaseModel):
    name: ClassName
    subject: SubjectName
    grade: GradeName

    @field_validator("name", "subject", "grade")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("班级信息至少需要 2 个字符")
        return normalized


class ClassJoinRequest(BaseModel):
    invite_code: str = Field(min_length=6, max_length=6)

    @field_validator("invite_code", mode="before")
    @classmethod
    def normalize_invite_code(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().upper()
        if len(normalized) != 6 or not normalized.isalnum():
            raise ValueError("邀请码应为 6 位字母或数字")
        return normalized


class ClassSummary(BaseModel):
    id: int
    name: str
    subject: str
    grade: str
    invite_code: str
    teacher_id: int
    teacher_name: str
    member_count: int
    created_at: datetime
    joined_at: datetime | None = None


class ClassMemberRead(BaseModel):
    user_id: int
    name: str
    phone: str
    joined_at: datetime


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "classwork-hub"
