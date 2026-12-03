from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from ..dependencies import CurrentUser, DbSession, TeacherUser
from ..grade_scope import (
    ensure_grade_workspace,
    grade_scope_label,
    require_teacher_grade_scope,
    student_has_grade,
)
from ..models import Announcement, Class, User
from ..permissions import (
    get_class_or_404,
    require_class_access,
    require_class_teacher,
    visible_class_ids,
)
from ..schemas import (
    AnnouncementCreateRequest,
    AnnouncementRead,
    AnnouncementUpdateRequest,
    GradeAnnouncementCreateRequest,
)


router = APIRouter(tags=["公告"])


def announcement_read(
    announcement: Announcement,
    *,
    class_name: str,
    teacher_name: str,
) -> AnnouncementRead:
    return AnnouncementRead(
        id=announcement.id,
        class_id=announcement.class_id,
        class_name=class_name,
        target_grades=list(announcement.target_grades or []),
        teacher_id=announcement.teacher_id,
        teacher_name=teacher_name,
        title=announcement.title,
        content=announcement.content,
        created_at=announcement.created_at,
        updated_at=announcement.updated_at,
    )


def _read_with_names(
    db: DbSession,
    announcement: Announcement,
) -> AnnouncementRead:
    row = db.execute(
        select(Class.name, User.name)
        .select_from(Announcement)
        .join(Class, Class.id == Announcement.class_id)
        .join(User, User.id == Announcement.teacher_id)
        .where(Announcement.id == announcement.id)
    ).one()
    return announcement_read(
        announcement,
        class_name=grade_scope_label(list(announcement.target_grades or []))
        if announcement.target_grades
        else row[0],
        teacher_name=row[1],
    )


def _get_announcement_or_404(db: DbSession, announcement_id: int) -> Announcement:
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="公告不存在",
        )
    return announcement


def _require_announcement_access(
    db: DbSession,
    announcement: Announcement,
    current_user: CurrentUser,
) -> None:
    target_grades = list(announcement.target_grades or [])
    if target_grades:
        if current_user.role == "teacher":
            if announcement.teacher_id == current_user.id:
                return
        elif current_user.grades and student_has_grade(current_user, target_grades):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权查看该公告",
        )
    classroom = get_class_or_404(db, announcement.class_id)
    require_class_access(db, classroom, current_user)


@router.post(
    "/grade-announcements",
    response_model=AnnouncementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_grade_announcement(
    payload: GradeAnnouncementCreateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> AnnouncementRead:
    target_grades = require_teacher_grade_scope(
        teacher,
        list(payload.target_grades),
    )
    workspace = ensure_grade_workspace(db, teacher)
    announcement = Announcement(
        class_id=workspace.id,
        target_grades=target_grades,
        teacher_id=teacher.id,
        title=payload.title,
        content=payload.content,
    )
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return announcement_read(
        announcement,
        class_name=grade_scope_label(target_grades),
        teacher_name=teacher.name,
    )


@router.get("/grade-announcements", response_model=list[AnnouncementRead])
def list_grade_announcements(
    current_user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=30, ge=1, le=100),
) -> list[AnnouncementRead]:
    rows = db.execute(
        select(Announcement, Class.name, User.name)
        .join(Class, Class.id == Announcement.class_id)
        .join(User, User.id == Announcement.teacher_id)
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
    ).all()
    result: list[AnnouncementRead] = []
    for announcement, _class_name, teacher_name in rows:
        target_grades = list(announcement.target_grades or [])
        if not target_grades:
            continue
        if current_user.role == "teacher":
            if announcement.teacher_id != current_user.id:
                continue
        elif not (
            current_user.grades
            and student_has_grade(current_user, target_grades)
        ):
            continue
        result.append(
            announcement_read(
                announcement,
                class_name=grade_scope_label(target_grades),
                teacher_name=teacher_name,
            )
        )
        if len(result) >= limit:
            break
    return result


@router.post(
    "/classes/{class_id}/announcements",
    response_model=AnnouncementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_announcement(
    class_id: int,
    payload: AnnouncementCreateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> AnnouncementRead:
    classroom = get_class_or_404(db, class_id)
    require_class_teacher(db, classroom, teacher)
    announcement = Announcement(
        class_id=classroom.id,
        teacher_id=teacher.id,
        title=payload.title,
        content=payload.content,
    )
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return announcement_read(
        announcement,
        class_name=grade_scope_label(list(announcement.target_grades or []))
        if announcement.target_grades
        else classroom.name,
        teacher_name=teacher.name,
    )


@router.get(
    "/classes/{class_id}/announcements",
    response_model=list[AnnouncementRead],
)
def list_announcements(
    class_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> list[AnnouncementRead]:
    classroom = get_class_or_404(db, class_id)
    require_class_access(db, classroom, current_user)
    teacher_name = db.scalar(select(User.name).where(User.id == classroom.teacher_id))
    announcements = db.scalars(
        select(Announcement)
        .where(Announcement.class_id == classroom.id)
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
    ).all()
    return [
        announcement_read(
            announcement,
            class_name=classroom.name,
            teacher_name=teacher_name or "",
        )
        for announcement in announcements
    ]


@router.get("/announcements", response_model=list[AnnouncementRead])
def list_visible_announcements(
    current_user: CurrentUser,
    db: DbSession,
    class_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
) -> list[AnnouncementRead]:
    if class_id is not None:
        classroom = get_class_or_404(db, class_id)
        require_class_access(db, classroom, current_user)
        class_ids = [classroom.id]
    else:
        class_ids = visible_class_ids(db, current_user)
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


@router.get("/announcements/{announcement_id}", response_model=AnnouncementRead)
def get_announcement(
    announcement_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> AnnouncementRead:
    announcement = _get_announcement_or_404(db, announcement_id)
    _require_announcement_access(db, announcement, current_user)
    return _read_with_names(db, announcement)


@router.patch("/announcements/{announcement_id}", response_model=AnnouncementRead)
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> AnnouncementRead:
    announcement = _get_announcement_or_404(db, announcement_id)
    classroom = get_class_or_404(db, announcement.class_id)
    require_class_teacher(db, classroom, teacher)
    if payload.title is not None:
        announcement.title = payload.title
    if payload.content is not None:
        announcement.content = payload.content
    db.commit()
    db.refresh(announcement)
    return announcement_read(
        announcement,
        class_name=classroom.name,
        teacher_name=teacher.name,
    )


@router.delete(
    "/announcements/{announcement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_announcement(
    announcement_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> Response:
    announcement = _get_announcement_or_404(db, announcement_id)
    classroom = get_class_or_404(db, announcement.class_id)
    require_class_teacher(db, classroom, teacher)
    db.delete(announcement)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
