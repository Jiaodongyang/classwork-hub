from __future__ import annotations

import re
import secrets

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Class, User


GRADE_VALUES = ("高一", "高二", "高三")
INTERNAL_GRADE_WORKSPACE_SUBJECT = "__grade_direct__"
INTERNAL_GRADE_WORKSPACE_NAME = "年级作业空间"
INVITE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def ordered_grades(values: list[str]) -> list[str]:
    """Return valid grades in product order, rejecting unknown duplicates."""
    clean = {value.strip() for value in values if value.strip()}
    unknown = clean.difference(GRADE_VALUES)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="年级只能是高一、高二或高三",
        )
    if len(clean) != len([value for value in values if value.strip()]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="年级不能重复选择",
        )
    return [grade for grade in GRADE_VALUES if grade in clean]


def parse_form_grades(raw: str) -> list[str]:
    values = [
        value
        for value in re.split(r"[,，、\s]+", raw.strip())
        if value
    ]
    if not values:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="请至少选择一个目标年级",
        )
    return ordered_grades(values)


def require_teacher_grade_scope(teacher: User, requested: list[str]) -> list[str]:
    clean = ordered_grades(requested)
    managed = ordered_grades(list(teacher.grades or []))
    if not managed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="请先在账号资料中设置管理的年级",
        )
    if any(grade not in managed for grade in clean):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只能向自己管理的年级发布内容",
        )
    return clean


def ensure_grade_workspace(db: Session, teacher: User) -> Class:
    """Provide the legacy class_id anchor used by assignment storage."""
    workspace = db.scalar(
        select(Class)
        .where(
            Class.teacher_id == teacher.id,
            Class.subject == INTERNAL_GRADE_WORKSPACE_SUBJECT,
        )
        .order_by(Class.id.asc())
    )
    if workspace is not None:
        return workspace

    for _attempt in range(20):
        invite_code = "".join(secrets.choice(INVITE_ALPHABET) for _ in range(6))
        if db.scalar(select(Class.id).where(Class.invite_code == invite_code)):
            continue
        workspace = Class(
            name=INTERNAL_GRADE_WORKSPACE_NAME,
            subject=INTERNAL_GRADE_WORKSPACE_SUBJECT,
            grade="高一/高二/高三",
            invite_code=invite_code,
            teacher_id=teacher.id,
        )
        db.add(workspace)
        db.flush()
        return workspace

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="年级作业空间初始化失败，请稍后重试",
    )


def grade_scope_label(grades: list[str]) -> str:
    return "、".join(grades) if grades else "旧版班级作业"


def student_has_grade(user: User, target_grades: list[str]) -> bool:
    return any(grade in target_grades for grade in (user.grades or []))
