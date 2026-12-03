from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from sqlalchemy import distinct, func, select

from ..dependencies import CurrentUser, DbSession, TeacherUser
from ..grade_scope import grade_scope_label, student_has_grade
from ..models import (
    Announcement,
    Assignment,
    Class,
    ClassMember,
    Submission,
    User,
)
from ..permissions import (
    get_class_or_404,
    require_class_teacher,
    visible_class_ids,
)
from ..schemas import (
    AnnouncementRead,
    AssignmentRead,
    ClassStatistics,
    DashboardSummary,
    GradeDashboardSummary,
    GradeStudentRead,
)
from .announcements import announcement_read
from .assignments import assignment_read_with_names
from ..storage import utc_aware


router = APIRouter(tags=["统计与首页"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _recent_announcements(
    db: DbSession,
    class_ids: list[int],
    *,
    limit: int = 5,
) -> list[AnnouncementRead]:
    if not class_ids:
        return []
    rows = db.execute(
        select(Announcement, Class.name, User.name)
        .join(Class, Class.id == Announcement.class_id)
        .join(User, User.id == Announcement.teacher_id)
        .where(Announcement.class_id.in_(class_ids))
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
        .limit(limit)
    ).all()
    return [
        announcement_read(
            announcement,
            class_name=class_name,
            teacher_name=teacher_name,
        )
        for announcement, class_name, teacher_name in rows
    ]


def _visible_direct_assignments(
    db: DbSession,
    user: User,
) -> list[tuple[Assignment, str]]:
    rows = db.execute(
        select(Assignment, User.name)
        .join(User, User.id == Assignment.teacher_id)
        .order_by(Assignment.due_at.asc(), Assignment.id.asc())
    ).all()
    visible: list[tuple[Assignment, str]] = []
    for assignment, teacher_name in rows:
        targets = list(assignment.target_grades or [])
        if not targets:
            continue
        if user.role == "teacher" and assignment.teacher_id == user.id:
            visible.append((assignment, teacher_name))
        elif user.role == "student" and student_has_grade(user, targets):
            visible.append((assignment, teacher_name))
    return visible


def _visible_direct_announcements(
    db: DbSession,
    user: User,
    *,
    limit: int = 5,
) -> list[AnnouncementRead]:
    rows = db.execute(
        select(Announcement, Class.name, User.name)
        .join(Class, Class.id == Announcement.class_id)
        .join(User, User.id == Announcement.teacher_id)
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
    ).all()
    result: list[AnnouncementRead] = []
    for announcement, _class_name, teacher_name in rows:
        targets = list(announcement.target_grades or [])
        if not targets:
            continue
        if user.role == "teacher" and announcement.teacher_id != user.id:
            continue
        if user.role == "student" and not student_has_grade(user, targets):
            continue
        result.append(
            announcement_read(
                announcement,
                class_name=grade_scope_label(targets),
                teacher_name=teacher_name,
            )
        )
        if len(result) >= limit:
            break
    return result


@router.get(
    "/classes/{class_id}/statistics",
    response_model=ClassStatistics,
)
def class_statistics(
    class_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> ClassStatistics:
    classroom = get_class_or_404(db, class_id)
    require_class_teacher(db, classroom, teacher)
    member_count = db.scalar(
        select(func.count(ClassMember.id)).where(
            ClassMember.class_id == classroom.id
        )
    ) or 0
    assignment_count = db.scalar(
        select(func.count(Assignment.id)).where(
            Assignment.class_id == classroom.id
        )
    ) or 0
    announcement_count = db.scalar(
        select(func.count(Announcement.id)).where(
            Announcement.class_id == classroom.id
        )
    ) or 0
    submission_counts = dict(
        db.execute(
            select(Submission.status, func.count(Submission.id))
            .join(Assignment, Assignment.id == Submission.assignment_id)
            .where(Assignment.class_id == classroom.id)
            .group_by(Submission.status)
        ).all()
    )
    submitted_count = sum(submission_counts.values())
    graded_count = int(submission_counts.get("graded", 0))
    pending_grading_count = int(submission_counts.get("submitted", 0))
    returned_count = int(submission_counts.get("returned", 0))
    expected_count = member_count * assignment_count
    completion_rate = (
        round(submitted_count / expected_count * 100, 2) if expected_count else 0.0
    )
    return ClassStatistics(
        class_id=classroom.id,
        class_name=classroom.name,
        member_count=member_count,
        assignment_count=assignment_count,
        announcement_count=announcement_count,
        submitted_count=submitted_count,
        graded_count=graded_count,
        pending_grading_count=pending_grading_count,
        returned_count=returned_count,
        completion_rate=completion_rate,
    )


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard(
    current_user: CurrentUser,
    db: DbSession,
) -> DashboardSummary:
    class_ids = visible_class_ids(db, current_user)
    now = _now()
    due_soon_end = now + timedelta(days=7)
    if current_user.role == "teacher":
        member_count = (
            db.scalar(
                select(func.count(distinct(ClassMember.user_id))).where(
                    ClassMember.class_id.in_(class_ids)
                )
            )
            if class_ids
            else 0
        ) or 0
        pending_grading_count = (
            db.scalar(
                select(func.count(Submission.id))
                .join(Assignment, Assignment.id == Submission.assignment_id)
                .where(
                    Assignment.class_id.in_(class_ids),
                    Submission.status == "submitted",
                )
            )
            if class_ids
            else 0
        ) or 0
        returned_count = 0
        raw_assignments = (
            db.execute(
                select(Assignment, Class.name, User.name)
                .join(Class, Class.id == Assignment.class_id)
                .join(User, User.id == Assignment.teacher_id)
                .where(
                    Assignment.class_id.in_(class_ids),
                    Assignment.due_at >= now,
                )
                .order_by(Assignment.due_at.asc(), Assignment.id.asc())
                .limit(8)
            ).all()
            if class_ids
            else []
        )
        due_soon_count = (
            db.scalar(
                select(func.count(Assignment.id)).where(
                    Assignment.class_id.in_(class_ids),
                    Assignment.due_at >= now,
                    Assignment.due_at <= due_soon_end,
                )
            )
            if class_ids
            else 0
        ) or 0
    else:
        member_count = (
            db.scalar(
                select(func.count(ClassMember.id)).where(
                    ClassMember.class_id.in_(class_ids)
                )
            )
            if class_ids
            else 0
        ) or 0
        pending_grading_count = 0
        returned_count = (
            db.scalar(
                select(func.count(Submission.id))
                .join(Assignment, Assignment.id == Submission.assignment_id)
                .where(
                    Assignment.class_id.in_(class_ids),
                    Submission.student_id == current_user.id,
                    Submission.status == "returned",
                )
            )
            if class_ids
            else 0
        ) or 0
        raw_assignments = (
            db.execute(
                select(Assignment, Class.name, User.name, Submission)
                .join(Class, Class.id == Assignment.class_id)
                .join(User, User.id == Assignment.teacher_id)
                .outerjoin(
                    Submission,
                    (Submission.assignment_id == Assignment.id)
                    & (Submission.student_id == current_user.id),
                )
                .where(
                    Assignment.class_id.in_(class_ids),
                    (Submission.id.is_(None))
                    | (Submission.status == "returned"),
                )
                .order_by(Assignment.due_at.asc(), Assignment.id.asc())
                .limit(8)
            ).all()
            if class_ids
            else []
        )
        due_soon_count = (
            db.scalar(
                select(func.count(Assignment.id))
                .select_from(Assignment)
                .outerjoin(
                    Submission,
                    (Submission.assignment_id == Assignment.id)
                    & (Submission.student_id == current_user.id),
                )
                .where(
                    Assignment.class_id.in_(class_ids),
                    Assignment.due_at >= now,
                    Assignment.due_at <= due_soon_end,
                    (Submission.id.is_(None))
                    | (Submission.status == "returned"),
                )
            )
            if class_ids
            else 0
        ) or 0

    if current_user.role == "teacher":
        todo = [
            assignment_read_with_names(
                assignment,
                class_name=class_name,
                teacher_name=teacher_name,
            )
            for assignment, class_name, teacher_name in raw_assignments
        ]
    else:
        todo = [
            assignment_read_with_names(
                assignment,
                class_name=class_name,
                teacher_name=teacher_name,
                my_submission_status=(
                    submission.status if submission is not None else None
                ),
            )
            for assignment, class_name, teacher_name, submission in raw_assignments
        ]
    return DashboardSummary(
        role=current_user.role,
        class_count=len(class_ids),
        member_count=int(member_count),
        pending_grading_count=int(pending_grading_count),
        due_soon_count=int(due_soon_count),
        returned_count=int(returned_count),
        recent_announcements=_recent_announcements(db, class_ids),
        todo_assignments=todo,
    )


@router.get("/grade-dashboard", response_model=GradeDashboardSummary)
def grade_dashboard(
    current_user: CurrentUser,
    db: DbSession,
) -> GradeDashboardSummary:
    now = _now()
    due_soon_end = now + timedelta(days=7)
    visible = _visible_direct_assignments(db, current_user)
    assignment_ids = [assignment.id for assignment, _ in visible] or [-1]

    all_students = db.scalars(
        select(User).where(User.role == "student").order_by(User.id)
    ).all()
    if current_user.role == "teacher":
        managed_grades = set(current_user.grades or [])
        scoped_students = [
            student
            for student in all_students
            if managed_grades.intersection(student.grades or [])
        ]
        pending_grading_count = db.scalar(
            select(func.count(Submission.id)).where(
                Submission.assignment_id.in_(assignment_ids),
                Submission.status == "submitted",
            )
        ) or 0
        returned_count = 0
        todo_rows = [
            (assignment, teacher_name)
            for assignment, teacher_name in visible
            if utc_aware(assignment.due_at) >= now
        ][:8]
        todo = [
            assignment_read_with_names(
                assignment,
                class_name=grade_scope_label(list(assignment.target_grades or [])),
                teacher_name=teacher_name,
            )
            for assignment, teacher_name in todo_rows
        ]
    else:
        scoped_students = [
            student
            for student in all_students
            if set(current_user.grades or []).intersection(student.grades or [])
        ]
        pending_grading_count = 0
        returned_count = db.scalar(
            select(func.count(Submission.id)).where(
                Submission.assignment_id.in_(assignment_ids),
                Submission.student_id == current_user.id,
                Submission.status == "returned",
            )
        ) or 0
        submission_rows = db.scalars(
            select(Submission).where(
                Submission.assignment_id.in_(assignment_ids),
                Submission.student_id == current_user.id,
            )
        ).all()
        submission_by_assignment = {
            submission.assignment_id: submission for submission in submission_rows
        }
        todo = [
            assignment_read_with_names(
                assignment,
                class_name=grade_scope_label(list(assignment.target_grades or [])),
                teacher_name=teacher_name,
                my_submission_status=(
                    submission_by_assignment[assignment.id].status
                    if assignment.id in submission_by_assignment
                    else None
                ),
            )
            for assignment, teacher_name in visible
            if assignment.id not in submission_by_assignment
            or submission_by_assignment[assignment.id].status == "returned"
        ][:8]

    due_soon_count = sum(
        1
        for assignment, _ in visible
        if now <= utc_aware(assignment.due_at) <= due_soon_end
        and (
            current_user.role == "teacher"
            or assignment.id not in submission_by_assignment
            or submission_by_assignment[assignment.id].status == "returned"
        )
    )
    return GradeDashboardSummary(
        role=current_user.role,
        grades=list(current_user.grades or []),
        student_count=len(scoped_students),
        pending_grading_count=int(pending_grading_count),
        due_soon_count=due_soon_count,
        returned_count=int(returned_count),
        recent_announcements=_visible_direct_announcements(db, current_user),
        todo_assignments=todo,
    )


@router.get("/grade-students", response_model=list[GradeStudentRead])
def list_grade_students(
    teacher: TeacherUser,
    db: DbSession,
) -> list[GradeStudentRead]:
    managed_grades = set(teacher.grades or [])
    if not managed_grades:
        return []
    students = db.scalars(
        select(User)
        .where(User.role == "student")
        .order_by(User.grades, User.name, User.id)
    ).all()
    return [
        GradeStudentRead(
            id=student.id,
            name=student.name,
            phone=student.phone,
            grades=list(student.grades or []),
            created_at=student.created_at,
        )
        for student in students
        if managed_grades.intersection(student.grades or [])
    ]
