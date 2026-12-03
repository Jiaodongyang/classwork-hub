from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..dependencies import CurrentUser, DbSession, StudentUser, TeacherUser
from ..grade_scope import INTERNAL_GRADE_WORKSPACE_SUBJECT
from ..models import Class, ClassMember, User
from ..schemas import (
    ClassCreateRequest,
    ClassJoinRequest,
    ClassMemberRead,
    ClassSummary,
)


router = APIRouter(prefix="/classes", tags=["班级"])

INVITE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
MAX_CLASS_STUDENTS = 200


def _generate_invite_code() -> str:
    return "".join(secrets.choice(INVITE_ALPHABET) for _ in range(6))


def _member_count_subquery():
    return (
        select(
            ClassMember.class_id,
            func.count(ClassMember.id).label("member_count"),
        )
        .group_by(ClassMember.class_id)
        .subquery()
    )


def _class_summary(
    classroom: Class,
    teacher_name: str,
    member_count: int,
    joined_at: datetime | None = None,
    *,
    invite_code: str | None = None,
) -> ClassSummary:
    return ClassSummary(
        id=classroom.id,
        name=classroom.name,
        subject=classroom.subject,
        grade=classroom.grade,
        invite_code=invite_code,
        teacher_id=classroom.teacher_id,
        teacher_name=teacher_name,
        member_count=member_count,
        created_at=classroom.created_at,
        joined_at=joined_at,
    )


@router.post("", response_model=ClassSummary, status_code=status.HTTP_201_CREATED)
def create_class(
    payload: ClassCreateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> ClassSummary:
    for _attempt in range(20):
        classroom = Class(
            name=payload.name,
            subject=payload.subject,
            grade=payload.grade,
            invite_code=_generate_invite_code(),
            teacher_id=teacher.id,
        )
        db.add(classroom)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(classroom)
        return _class_summary(
            classroom,
            teacher.name,
            0,
            invite_code=classroom.invite_code,
        )

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="邀请码生成失败，请稍后重试",
    )


@router.get("", response_model=list[ClassSummary])
def list_classes(current_user: CurrentUser, db: DbSession) -> list[ClassSummary]:
    member_counts = _member_count_subquery()

    if current_user.role == "teacher":
        rows = db.execute(
            select(
                Class,
                User.name.label("teacher_name"),
                func.coalesce(member_counts.c.member_count, 0),
            )
            .join(User, User.id == Class.teacher_id)
            .outerjoin(member_counts, member_counts.c.class_id == Class.id)
            .where(
                Class.teacher_id == current_user.id,
                Class.subject != INTERNAL_GRADE_WORKSPACE_SUBJECT,
            )
            .order_by(Class.created_at.desc(), Class.id.desc())
        ).all()
        return [
            _class_summary(
                classroom,
                teacher_name,
                member_count,
                invite_code=classroom.invite_code,
            )
            for classroom, teacher_name, member_count in rows
        ]

    rows = db.execute(
        select(
            Class,
            User.name.label("teacher_name"),
            func.coalesce(member_counts.c.member_count, 0),
            ClassMember.joined_at,
        )
        .join(ClassMember, ClassMember.class_id == Class.id)
        .join(User, User.id == Class.teacher_id)
        .outerjoin(member_counts, member_counts.c.class_id == Class.id)
        .where(
            ClassMember.user_id == current_user.id,
            Class.subject != INTERNAL_GRADE_WORKSPACE_SUBJECT,
        )
        .order_by(ClassMember.joined_at.desc(), Class.id.desc())
    ).all()
    return [
        _class_summary(classroom, teacher_name, member_count, joined_at)
        for classroom, teacher_name, member_count, joined_at in rows
    ]


@router.post(
    "/join",
    response_model=ClassSummary,
    status_code=status.HTTP_201_CREATED,
)
def join_class(
    payload: ClassJoinRequest,
    student: StudentUser,
    db: DbSession,
) -> ClassSummary:
    classroom = db.scalar(
        select(Class).where(Class.invite_code == payload.invite_code)
    )
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="邀请码无效，请向老师确认",
        )

    existing = db.scalar(
        select(ClassMember.id).where(
            ClassMember.class_id == classroom.id,
            ClassMember.user_id == student.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="你已经加入这个班级",
        )

    member_count = db.scalar(
        select(func.count(ClassMember.id)).where(
            ClassMember.class_id == classroom.id
        )
    ) or 0
    if member_count >= MAX_CLASS_STUDENTS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"班级人数已达 {MAX_CLASS_STUDENTS} 人上限，请联系老师",
        )

    membership = ClassMember(class_id=classroom.id, user_id=student.id)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="你已经加入这个班级",
        ) from None
    db.refresh(membership)

    teacher_name = db.scalar(
        select(User.name).where(User.id == classroom.teacher_id)
    )
    member_count = db.scalar(
        select(func.count(ClassMember.id)).where(
            ClassMember.class_id == classroom.id
        )
    )
    return _class_summary(
        classroom,
        teacher_name or "",
        member_count or 0,
        membership.joined_at,
    )


@router.get("/{class_id}", response_model=ClassSummary)
def get_class(
    class_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> ClassSummary:
    classroom = db.get(Class, class_id)
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="班级不存在",
        )

    membership = None
    if current_user.role == "teacher":
        allowed = classroom.teacher_id == current_user.id
    else:
        membership = db.scalar(
            select(ClassMember).where(
                ClassMember.class_id == class_id,
                ClassMember.user_id == current_user.id,
            )
        )
        allowed = membership is not None

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权查看该班级",
        )

    teacher_name = db.scalar(
        select(User.name).where(User.id == classroom.teacher_id)
    )
    member_count = db.scalar(
        select(func.count(ClassMember.id)).where(
            ClassMember.class_id == classroom.id
        )
    )
    return _class_summary(
        classroom,
        teacher_name or "",
        member_count or 0,
        membership.joined_at if membership is not None else None,
        invite_code=(
            classroom.invite_code if current_user.role == "teacher" else None
        ),
    )


@router.get("/{class_id}/members", response_model=list[ClassMemberRead])
def list_class_members(
    class_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> list[ClassMemberRead]:
    classroom = db.get(Class, class_id)
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="班级不存在",
        )
    if classroom.teacher_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有任课老师可以查看班级成员",
        )

    rows = db.execute(
        select(User.id, User.name, User.phone, ClassMember.joined_at)
        .join(ClassMember, ClassMember.user_id == User.id)
        .where(ClassMember.class_id == class_id)
        .order_by(ClassMember.joined_at, User.id)
    ).all()
    return [
        ClassMemberRead(
            user_id=user_id,
            name=name,
            phone=phone,
            joined_at=joined_at,
        )
        for user_id, name, phone, joined_at in rows
    ]
