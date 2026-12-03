from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .grade_scope import (
    INTERNAL_GRADE_WORKSPACE_SUBJECT,
    student_has_grade,
)
from .models import Assignment, Class, ClassMember, Submission, User


def get_class_or_404(db: Session, class_id: int) -> Class:
    classroom = db.get(Class, class_id)
    if classroom is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="班级不存在",
        )
    return classroom


def require_class_teacher(
    db: Session,
    classroom: Class,
    user: User,
) -> Class:
    if classroom.teacher_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有任课老师可以执行此操作",
        )
    return classroom


def require_class_member(
    db: Session,
    classroom: Class,
    user: User,
) -> ClassMember:
    membership = db.scalar(
        select(ClassMember).where(
            ClassMember.class_id == classroom.id,
            ClassMember.user_id == user.id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="你尚未加入该班级",
        )
    return membership


def require_class_access(
    db: Session,
    classroom: Class,
    user: User,
) -> ClassMember | None:
    if user.role == "teacher" and classroom.teacher_id == user.id:
        return None
    if user.role == "student":
        return require_class_member(db, classroom, user)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="无权访问该班级",
    )


def visible_class_ids(db: Session, user: User) -> list[int]:
    """Return class IDs the current user is allowed to read."""
    if user.role == "teacher":
        statement = select(Class.id).where(
            Class.teacher_id == user.id,
            Class.subject != INTERNAL_GRADE_WORKSPACE_SUBJECT,
        )
    else:
        statement = (
            select(ClassMember.class_id)
            .join(Class, Class.id == ClassMember.class_id)
            .where(
                ClassMember.user_id == user.id,
                Class.subject != INTERNAL_GRADE_WORKSPACE_SUBJECT,
            )
        )
    return list(db.scalars(statement).all())


def get_assignment_or_404(db: Session, assignment_id: int) -> Assignment:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="作业不存在",
        )
    return assignment


def require_assignment_teacher(
    db: Session,
    assignment: Assignment,
    user: User,
) -> Assignment:
    if assignment.teacher_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有任课老师可以管理该作业",
        )
    return assignment


def require_assignment_access(
    db: Session,
    assignment: Assignment,
    user: User,
) -> Assignment:
    if user.role == "teacher":
        return require_assignment_teacher(db, assignment, user)

    target_grades = list(assignment.target_grades or [])
    if target_grades:
        if not user.grades:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="请先在账号资料中选择你的年级",
            )
        if student_has_grade(user, target_grades):
            return assignment
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="这份作业不属于你的年级",
        )

    classroom = get_class_or_404(db, assignment.class_id)
    require_class_member(db, classroom, user)
    return assignment


def get_submission_or_404(db: Session, submission_id: int) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="提交记录不存在",
        )
    return submission


def require_submission_access(
    db: Session,
    submission: Submission,
    user: User,
) -> Submission:
    assignment = get_assignment_or_404(db, submission.assignment_id)
    if user.role == "teacher" and assignment.teacher_id == user.id:
        return submission
    if user.role == "student" and submission.student_id == user.id:
        return submission
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="无权查看该提交记录",
    )
