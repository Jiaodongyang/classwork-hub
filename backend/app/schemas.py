from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


PhoneNumber = Annotated[str, StringConstraints(pattern=r"^1[3-9]\d{9}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=72)]
DisplayName = Annotated[str, StringConstraints(min_length=2, max_length=30)]
UserRole = Literal["teacher", "student"]
UserGrade = Literal["高一", "高二", "高三"]
ClassName = Annotated[str, StringConstraints(min_length=2, max_length=80)]
SubjectName = Annotated[str, StringConstraints(min_length=2, max_length=40)]
GradeName = Annotated[str, StringConstraints(min_length=2, max_length=40)]
AssignmentTitle = Annotated[str, StringConstraints(min_length=2, max_length=120)]
AnnouncementTitle = Annotated[str, StringConstraints(min_length=2, max_length=120)]
PaperTitle = Annotated[str, StringConstraints(min_length=2, max_length=160)]
SubmissionStatus = Literal["submitted", "graded", "returned"]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _normalize_multiline_text(value: str) -> str:
    """Keep paragraph breaks while removing only surrounding whitespace."""
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


class ApiModel(BaseModel):
    """Normalize every datetime field stored by SQLite to explicit UTC."""

    @field_validator("*", mode="after")
    @classmethod
    def normalize_datetime(cls, value: object) -> object:
        if isinstance(value, datetime):
            return _as_utc(value)
        return value


class RegisterRequest(ApiModel):
    phone: PhoneNumber
    password: Password
    name: DisplayName
    role: UserRole
    grades: list[UserGrade] = Field(min_length=1, max_length=3)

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

    @model_validator(mode="after")
    def validate_grade_selection(self) -> RegisterRequest:
        if len(set(self.grades)) != len(self.grades):
            raise ValueError("年级不能重复选择")
        if self.role == "student" and len(self.grades) != 1:
            raise ValueError("学生只能选择一个年级")
        return self


class LoginRequest(ApiModel):
    phone: PhoneNumber
    password: Password


class ProfileUpdateRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    name: DisplayName | None = None
    grades: list[UserGrade] | None = Field(default=None, min_length=1, max_length=3)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("姓名至少需要 2 个字符")
        return normalized

    @field_validator("grades")
    @classmethod
    def unique_grades(
        cls, value: list[UserGrade] | None
    ) -> list[UserGrade] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("年级不能重复选择")
        return value

    @model_validator(mode="after")
    def require_change(self) -> ProfileUpdateRequest:
        if self.name is None and self.grades is None:
            raise ValueError("至少需要修改一项资料")
        return self


class UserRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str
    name: str
    role: UserRole
    grades: list[UserGrade] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AuthResponse(ApiModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead


class ClassCreateRequest(ApiModel):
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


class ClassJoinRequest(ApiModel):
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


class ClassSummary(ApiModel):
    id: int
    name: str
    subject: str
    grade: str
    invite_code: str | None
    teacher_id: int
    teacher_name: str
    member_count: int
    created_at: datetime
    joined_at: datetime | None = None


class ClassMemberRead(ApiModel):
    user_id: int
    name: str
    phone: str
    joined_at: datetime


class AttachmentRead(ApiModel):
    file_name: str
    mime_type: str
    size: int
    download_url: str


class AssignmentCreateRequest(ApiModel):
    title: AssignmentTitle
    content: str = Field(default="", max_length=10000)
    due_at: datetime

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        return _normalize_multiline_text(value)


class AssignmentUpdateRequest(ApiModel):
    title: AssignmentTitle | None = None
    content: str | None = Field(default=None, max_length=10000)
    due_at: datetime | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return " ".join(value.split())

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_multiline_text(value)

    @model_validator(mode="after")
    def require_change(self) -> AssignmentUpdateRequest:
        if self.title is None and self.content is None and self.due_at is None:
            raise ValueError("至少需要修改一个字段")
        return self


class SubmissionRead(ApiModel):
    id: int
    assignment_id: int
    student_id: int
    student_name: str
    content: str
    images: list[AttachmentRead]
    status: SubmissionStatus
    score: int | None
    feedback: str | None
    return_reason: str | None
    submitted_at: datetime
    graded_at: datetime | None
    updated_at: datetime


class AssignmentRead(ApiModel):
    id: int
    class_id: int
    class_name: str
    target_grades: list[UserGrade] = Field(default_factory=list)
    teacher_id: int
    teacher_name: str
    title: str
    content: str
    attachments: list[AttachmentRead]
    due_at: datetime
    is_overdue: bool
    created_at: datetime
    updated_at: datetime
    my_submission_status: SubmissionStatus | None = None


class AssignmentDetail(AssignmentRead):
    my_submission: SubmissionRead | None = None


class SubmissionCreateRequest(ApiModel):
    content: str = Field(default="", max_length=10000)


class GradeRequest(ApiModel):
    score: int = Field(ge=0, le=100)
    feedback: str | None = Field(default=None, max_length=5000)

    @field_validator("feedback")
    @classmethod
    def normalize_feedback(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class ReturnSubmissionRequest(ApiModel):
    reason: str = Field(min_length=2, max_length=5000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("打回原因至少需要 2 个字符")
        return normalized


class StudentSubmissionState(ApiModel):
    student_id: int
    student_name: str
    phone: str
    status: Literal["not_submitted", "submitted", "graded", "returned", "overdue"]
    submission_id: int | None = None
    score: int | None = None
    submitted_at: datetime | None = None


class AssignmentStatistics(ApiModel):
    assignment_id: int
    title: str
    due_at: datetime
    is_overdue: bool
    total_students: int
    submitted_count: int
    graded_count: int
    returned_count: int
    not_submitted_count: int
    overdue_count: int
    completion_rate: float
    students: list[StudentSubmissionState]


class PaperUpdateRequest(ApiModel):
    title: PaperTitle | None = None
    subject: SubjectName | None = None
    grade: GradeName | None = None
    tags: list[str] | None = Field(default=None, max_length=20)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return " ".join(value.split())

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized: list[str] = []
        for tag in value:
            clean = " ".join(tag.split())
            if not clean:
                continue
            if len(clean) > 20:
                raise ValueError("单个标签不能超过 20 个字符")
            if clean not in normalized:
                normalized.append(clean)
        return normalized[:20]

    @model_validator(mode="after")
    def require_change(self) -> PaperUpdateRequest:
        if (
            self.title is None
            and self.subject is None
            and self.grade is None
            and self.tags is None
        ):
            raise ValueError("至少需要修改一个字段")
        return self


class PaperRead(ApiModel):
    id: int
    title: str
    subject: str
    grade: str
    tags: list[str]
    file_name: str
    mime_type: str
    file_size: int
    uploader_id: int
    uploader_name: str
    download_url: str
    is_favorited: bool
    created_at: datetime


class FavoriteRead(ApiModel):
    paper: PaperRead
    created_at: datetime


class AnnouncementCreateRequest(ApiModel):
    title: AnnouncementTitle
    content: str = Field(min_length=2, max_length=10000)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("公告内容至少需要 2 个字符")
        return normalized

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        normalized = _normalize_multiline_text(value)
        if len(normalized) < 2:
            raise ValueError("公告内容至少需要 2 个字符")
        return normalized


class GradeAnnouncementCreateRequest(AnnouncementCreateRequest):
    target_grades: list[UserGrade] = Field(min_length=1, max_length=3)

    @field_validator("target_grades")
    @classmethod
    def unique_grades(cls, value: list[UserGrade]) -> list[UserGrade]:
        if len(set(value)) != len(value):
            raise ValueError("年级不能重复选择")
        return value


class AnnouncementUpdateRequest(ApiModel):
    title: AnnouncementTitle | None = None
    content: str | None = Field(default=None, min_length=2, max_length=10000)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("公告内容至少需要 2 个字符")
        return normalized

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _normalize_multiline_text(value)
        if len(normalized) < 2:
            raise ValueError("公告内容至少需要 2 个字符")
        return normalized

    @model_validator(mode="after")
    def require_change(self) -> AnnouncementUpdateRequest:
        if self.title is None and self.content is None:
            raise ValueError("至少需要修改一个字段")
        return self


class AnnouncementRead(ApiModel):
    id: int
    class_id: int
    class_name: str
    target_grades: list[UserGrade] = Field(default_factory=list)
    teacher_id: int
    teacher_name: str
    title: str
    content: str
    created_at: datetime
    updated_at: datetime


class ClassStatistics(ApiModel):
    class_id: int
    class_name: str
    member_count: int
    assignment_count: int
    announcement_count: int
    submitted_count: int
    graded_count: int
    pending_grading_count: int
    returned_count: int
    completion_rate: float


class DashboardSummary(ApiModel):
    role: UserRole
    class_count: int
    member_count: int
    pending_grading_count: int
    due_soon_count: int
    returned_count: int
    recent_announcements: list[AnnouncementRead]
    todo_assignments: list[AssignmentRead]


class GradeDashboardSummary(ApiModel):
    role: UserRole
    grades: list[UserGrade] = Field(default_factory=list)
    student_count: int
    pending_grading_count: int
    due_soon_count: int
    returned_count: int
    recent_announcements: list[AnnouncementRead]
    todo_assignments: list[AssignmentRead]


class GradeStudentRead(ApiModel):
    id: int
    name: str
    phone: str
    grades: list[UserGrade] = Field(default_factory=list)
    created_at: datetime


class HealthResponse(ApiModel):
    status: Literal["ok"] = "ok"
    service: str = "classwork-hub"
