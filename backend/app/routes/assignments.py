from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..dependencies import CurrentUser, DbSession, StudentUser, TeacherUser
from ..grade_scope import (
    ensure_grade_workspace,
    grade_scope_label,
    parse_form_grades,
    require_teacher_grade_scope,
    student_has_grade,
)
from ..models import Assignment, ClassMember, Submission, User
from ..permissions import (
    get_assignment_or_404,
    get_class_or_404,
    get_submission_or_404,
    require_assignment_access,
    require_assignment_teacher,
    require_class_access,
    require_class_member,
    require_class_teacher,
    require_submission_access,
)
from ..schemas import (
    AssignmentDetail,
    AssignmentRead,
    AssignmentStatistics,
    AssignmentUpdateRequest,
    GradeRequest,
    ReturnSubmissionRequest,
    StudentSubmissionState,
    SubmissionRead,
)
from ..storage import (
    ASSIGNMENT_POLICY,
    MAX_SUBMISSION_IMAGES,
    SUBMISSION_POLICY,
    attachment_meta,
    delete_stored_file,
    save_upload,
    stored_file_path,
    utc_aware,
)


router = APIRouter(tags=["作业与提交"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_form_text(
    value: str | None,
    *,
    field: str,
    max_length: int,
    preserve_newlines: bool = False,
) -> str:
    raw = value or ""
    if preserve_newlines:
        normalized = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    else:
        normalized = " ".join(raw.split())
    if len(normalized) > max_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field}不能超过 {max_length} 个字符",
        )
    return normalized


def _ensure_future_due(due_at: datetime) -> datetime:
    due = utc_aware(due_at)
    if due <= _now():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="截止时间必须晚于当前时间",
        )
    return due


def _assignment_attachments(assignment: Assignment) -> list[dict[str, Any]]:
    return [
        attachment_meta(
            item,
            f"/api/assignments/{assignment.id}/attachments/{index}",
        )
        for index, item in enumerate(assignment.attachment_meta or [])
    ]


def _submission_images(submission: Submission) -> list[dict[str, Any]]:
    return [
        attachment_meta(
            item,
            f"/api/submissions/{submission.id}/images/{index}",
        )
        for index, item in enumerate(submission.image_meta or [])
    ]


def _teacher_name(db: DbSession, teacher_id: int) -> str:
    return db.scalar(select(User.name).where(User.id == teacher_id)) or ""


def assignment_read_with_names(
    assignment: Assignment,
    *,
    class_name: str,
    teacher_name: str,
    my_submission_status: str | None = None,
) -> AssignmentRead:
    return AssignmentRead(
        id=assignment.id,
        class_id=assignment.class_id,
        class_name=class_name,
        target_grades=list(assignment.target_grades or []),
        teacher_id=assignment.teacher_id,
        teacher_name=teacher_name,
        title=assignment.title,
        content=assignment.content,
        attachments=_assignment_attachments(assignment),
        due_at=assignment.due_at,
        is_overdue=utc_aware(assignment.due_at) < _now(),
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
        my_submission_status=my_submission_status,
    )


def _submission_read(
    db: DbSession,
    submission: Submission,
) -> SubmissionRead:
    student_name = db.scalar(select(User.name).where(User.id == submission.student_id))
    return SubmissionRead(
        id=submission.id,
        assignment_id=submission.assignment_id,
        student_id=submission.student_id,
        student_name=student_name or "",
        content=submission.content,
        images=_submission_images(submission),
        status=submission.status,
        score=submission.score,
        feedback=submission.feedback,
        return_reason=submission.return_reason,
        submitted_at=submission.submitted_at,
        graded_at=submission.graded_at,
        updated_at=submission.updated_at,
    )


async def _save_assignment_files(files: list[UploadFile] | None) -> list[dict[str, Any]]:
    files = [file for file in (files or []) if file.filename]
    if not files:
        return []
    if len(files) > ASSIGNMENT_POLICY.max_files:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"作业附件最多 {ASSIGNMENT_POLICY.max_files} 个",
        )
    saved: list[dict[str, Any]] = []
    try:
        for file in files:
            saved.append(await save_upload(file, policy=ASSIGNMENT_POLICY))
    except Exception:
        for item in saved:
            delete_stored_file(str(item["storage_path"]))
        raise
    return saved


async def _save_submission_files(files: list[UploadFile] | None) -> list[dict[str, Any]]:
    files = [file for file in (files or []) if file.filename]
    if len(files) > MAX_SUBMISSION_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"每次提交最多上传 {MAX_SUBMISSION_IMAGES} 张图片",
        )
    saved: list[dict[str, Any]] = []
    try:
        for file in files:
            saved.append(await save_upload(file, policy=SUBMISSION_POLICY))
    except Exception:
        for item in saved:
            delete_stored_file(str(item["storage_path"]))
        raise
    return saved


@router.post(
    "/classes/{class_id}/assignments",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_assignment(
    class_id: int,
    teacher: TeacherUser,
    db: DbSession,
    title: Annotated[str, Form()],
    due_at: Annotated[datetime, Form()],
    content: Annotated[str, Form()] = "",
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> AssignmentRead:
    classroom = get_class_or_404(db, class_id)
    require_class_teacher(db, classroom, teacher)
    clean_title = _normalize_form_text(title, field="作业标题", max_length=120)
    if len(clean_title) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="作业标题至少需要 2 个字符",
        )
    clean_content = _normalize_form_text(
        content,
        field="作业内容",
        max_length=10000,
        preserve_newlines=True,
    )
    normalized_due = _ensure_future_due(due_at)
    attachments = await _save_assignment_files(files)

    assignment = Assignment(
        class_id=classroom.id,
        teacher_id=teacher.id,
        title=clean_title,
        content=clean_content,
        attachment_meta=attachments,
        due_at=normalized_due,
    )
    db.add(assignment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        for item in attachments:
            delete_stored_file(str(item["storage_path"]))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="作业创建冲突，请稍后重试",
        ) from None
    db.refresh(assignment)
    return assignment_read_with_names(
        assignment,
        class_name=classroom.name,
        teacher_name=teacher.name,
    )


@router.post(
    "/grade-assignments",
    response_model=AssignmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_grade_assignment(
    teacher: TeacherUser,
    db: DbSession,
    title: Annotated[str, Form()],
    due_at: Annotated[datetime, Form()],
    target_grades: Annotated[str, Form()],
    content: Annotated[str, Form()] = "",
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> AssignmentRead:
    clean_grades = require_teacher_grade_scope(
        teacher,
        parse_form_grades(target_grades),
    )
    clean_title = _normalize_form_text(title, field="作业标题", max_length=120)
    if len(clean_title) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="作业标题至少需要 2 个字符",
        )
    clean_content = _normalize_form_text(
        content,
        field="作业内容",
        max_length=10000,
        preserve_newlines=True,
    )
    normalized_due = _ensure_future_due(due_at)
    workspace = ensure_grade_workspace(db, teacher)
    attachments = await _save_assignment_files(files)
    assignment = Assignment(
        class_id=workspace.id,
        target_grades=clean_grades,
        teacher_id=teacher.id,
        title=clean_title,
        content=clean_content,
        attachment_meta=attachments,
        due_at=normalized_due,
    )
    db.add(assignment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        for item in attachments:
            delete_stored_file(str(item["storage_path"]))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="作业创建冲突，请稍后重试",
        ) from None
    db.refresh(assignment)
    return assignment_read_with_names(
        assignment,
        class_name=grade_scope_label(clean_grades),
        teacher_name=teacher.name,
    )


@router.get("/grade-assignments", response_model=list[AssignmentRead])
def list_grade_assignments(
    current_user: CurrentUser,
    db: DbSession,
) -> list[AssignmentRead]:
    rows = db.execute(
        select(Assignment, User.name.label("teacher_name"))
        .join(User, User.id == Assignment.teacher_id)
        .order_by(Assignment.due_at.asc(), Assignment.id.desc())
    ).all()
    visible: list[tuple[Assignment, str]] = []
    for assignment, teacher_name in rows:
        targets = list(assignment.target_grades or [])
        if not targets:
            continue
        if current_user.role == "teacher":
            if assignment.teacher_id == current_user.id:
                visible.append((assignment, teacher_name))
        elif student_has_grade(current_user, targets):
            visible.append((assignment, teacher_name))

    if current_user.role == "student":
        submissions = db.scalars(
            select(Submission).where(
                Submission.assignment_id.in_(
                    [assignment.id for assignment, _ in visible] or [-1]
                ),
                Submission.student_id == current_user.id,
            )
        ).all()
        status_by_assignment = {
            submission.assignment_id: submission.status for submission in submissions
        }
    else:
        status_by_assignment = {}

    return [
        assignment_read_with_names(
            assignment,
            class_name=grade_scope_label(list(assignment.target_grades or [])),
            teacher_name=teacher_name,
            my_submission_status=status_by_assignment.get(assignment.id),
        )
        for assignment, teacher_name in visible
    ]


@router.get(
    "/classes/{class_id}/assignments",
    response_model=list[AssignmentRead],
)
def list_assignments(
    class_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> list[AssignmentRead]:
    classroom = get_class_or_404(db, class_id)
    require_class_access(db, classroom, current_user)
    assignments = db.scalars(
        select(Assignment)
        .where(Assignment.class_id == class_id)
        .order_by(Assignment.due_at.asc(), Assignment.id.desc())
    ).all()
    teacher_name = _teacher_name(db, classroom.teacher_id)
    if current_user.role == "student":
        submissions = db.scalars(
            select(Submission).where(
                Submission.assignment_id.in_(
                    [assignment.id for assignment in assignments] or [-1]
                ),
                Submission.student_id == current_user.id,
            )
        ).all()
        status_by_assignment = {
            submission.assignment_id: submission.status for submission in submissions
        }
    else:
        status_by_assignment = {}
    return [
        assignment_read_with_names(
            assignment,
            class_name=classroom.name,
            teacher_name=teacher_name,
            my_submission_status=status_by_assignment.get(assignment.id),
        )
        for assignment in assignments
    ]


@router.get("/assignments/{assignment_id}", response_model=AssignmentDetail)
def get_assignment(
    assignment_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> AssignmentDetail:
    assignment = get_assignment_or_404(db, assignment_id)
    classroom = get_class_or_404(db, assignment.class_id)
    require_assignment_access(db, assignment, current_user)
    my_submission = None
    if current_user.role == "student":
        submission = db.scalar(
            select(Submission).where(
                Submission.assignment_id == assignment.id,
                Submission.student_id == current_user.id,
            )
        )
        if submission is not None:
            my_submission = _submission_read(db, submission)
    base = assignment_read_with_names(
        assignment,
        class_name=grade_scope_label(list(assignment.target_grades or []))
        if assignment.target_grades
        else classroom.name,
        teacher_name=_teacher_name(db, assignment.teacher_id),
        my_submission_status=my_submission.status if my_submission else None,
    )
    return AssignmentDetail(**base.model_dump(), my_submission=my_submission)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentRead)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> AssignmentRead:
    assignment = get_assignment_or_404(db, assignment_id)
    classroom = get_class_or_404(db, assignment.class_id)
    require_assignment_teacher(db, assignment, teacher)
    if payload.title is not None:
        clean_title = " ".join(payload.title.split())
        if len(clean_title) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="作业标题至少需要 2 个字符",
            )
        assignment.title = clean_title
    if payload.content is not None:
        assignment.content = payload.content
    if payload.due_at is not None:
        assignment.due_at = _ensure_future_due(payload.due_at)
    db.commit()
    db.refresh(assignment)
    return assignment_read_with_names(
        assignment,
        class_name=grade_scope_label(list(assignment.target_grades or []))
        if assignment.target_grades
        else classroom.name,
        teacher_name=teacher.name,
    )


@router.delete(
    "/assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_assignment(
    assignment_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> Response:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_teacher(db, assignment, teacher)
    attachment_paths = [
        str(item.get("storage_path"))
        for item in (assignment.attachment_meta or [])
        if item.get("storage_path")
    ]
    submission_image_paths = [
        str(item.get("storage_path"))
        for submission in assignment.submissions
        for item in (submission.image_meta or [])
        if item.get("storage_path")
    ]
    db.delete(assignment)
    db.commit()
    for path in set(attachment_paths + submission_image_paths):
        delete_stored_file(path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/assignments/{assignment_id}/attachments/{attachment_index}")
def download_assignment_attachment(
    assignment_id: int,
    attachment_index: int,
    current_user: CurrentUser,
    db: DbSession,
) -> FileResponse:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_access(db, assignment, current_user)
    attachments = assignment.attachment_meta or []
    if attachment_index < 0 or attachment_index >= len(attachments):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="附件不存在",
        )
    meta = attachments[attachment_index]
    return FileResponse(
        stored_file_path(str(meta["storage_path"])),
        media_type=str(meta.get("mime_type", "application/octet-stream")),
        filename=str(meta.get("file_name", "attachment")),
    )


@router.post(
    "/assignments/{assignment_id}/submissions",
    response_model=SubmissionRead,
    status_code=status.HTTP_201_CREATED,
)
async def submit_assignment(
    assignment_id: int,
    student: StudentUser,
    db: DbSession,
    content: Annotated[str, Form()] = "",
    images: Annotated[list[UploadFile] | None, File()] = None,
) -> SubmissionRead:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_access(db, assignment, student)
    submission = db.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment.id,
            Submission.student_id == student.id,
        )
    )
    resubmitting_returned = submission is not None and submission.status == "returned"
    if utc_aware(assignment.due_at) <= _now() and not resubmitting_returned:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="作业已截止，不能再提交",
        )

    clean_content = _normalize_form_text(
        content,
        field="提交内容",
        max_length=10000,
        preserve_newlines=True,
    )
    saved_images = await _save_submission_files(images)
    old_images = list((submission.image_meta if submission else []) or [])
    if not clean_content and not saved_images and not old_images:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="请填写文字内容或上传图片",
        )
    if submission is not None and submission.status == "graded":
        for item in saved_images:
            delete_stored_file(str(item["storage_path"]))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该提交已经批改，不能直接修改",
        )
    # A text-only resubmission keeps the previously uploaded images. Selecting
    # new images replaces the old set, matching the current mobile form.
    final_images = saved_images or old_images
    if submission is None:
        submission = Submission(
            assignment_id=assignment.id,
            student_id=student.id,
            content=clean_content,
            image_meta=final_images,
            status="submitted",
        )
        db.add(submission)
    else:
        submission.content = clean_content
        submission.image_meta = final_images
        submission.status = "submitted"
        submission.score = None
        submission.feedback = None
        submission.graded_at = None
        submission.submitted_at = _now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        for item in saved_images:
            delete_stored_file(str(item["storage_path"]))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="提交冲突，请刷新后重试",
        ) from None
    db.refresh(submission)
    for item in old_images:
        if item.get("storage_path") not in {
            final_item.get("storage_path") for final_item in final_images
        }:
            delete_stored_file(str(item["storage_path"]))
    return _submission_read(db, submission)


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=list[SubmissionRead],
)
def list_submissions(
    assignment_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> list[SubmissionRead]:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_teacher(db, assignment, teacher)
    submissions = db.scalars(
        select(Submission)
        .where(Submission.assignment_id == assignment_id)
        .order_by(Submission.submitted_at.asc(), Submission.id.asc())
    ).all()
    return [_submission_read(db, submission) for submission in submissions]


@router.get(
    "/assignments/{assignment_id}/submission",
    response_model=SubmissionRead,
)
def get_my_submission(
    assignment_id: int,
    student: StudentUser,
    db: DbSession,
) -> SubmissionRead:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_access(db, assignment, student)
    submission = db.scalar(
        select(Submission).where(
            Submission.assignment_id == assignment.id,
            Submission.student_id == student.id,
        )
    )
    if submission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="你还没有提交这份作业",
        )
    return _submission_read(db, submission)


@router.get("/submissions/{submission_id}", response_model=SubmissionRead)
def get_submission(
    submission_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> SubmissionRead:
    submission = get_submission_or_404(db, submission_id)
    require_submission_access(db, submission, current_user)
    return _submission_read(db, submission)


@router.get("/submissions/{submission_id}/images/{image_index}")
def download_submission_image(
    submission_id: int,
    image_index: int,
    current_user: CurrentUser,
    db: DbSession,
) -> FileResponse:
    submission = get_submission_or_404(db, submission_id)
    require_submission_access(db, submission, current_user)
    images = submission.image_meta or []
    if image_index < 0 or image_index >= len(images):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="图片不存在",
        )
    meta = images[image_index]
    return FileResponse(
        stored_file_path(str(meta["storage_path"])),
        media_type=str(meta.get("mime_type", "application/octet-stream")),
        filename=str(meta.get("file_name", "image")),
    )


@router.post(
    "/submissions/{submission_id}/grade",
    response_model=SubmissionRead,
)
def grade_submission(
    submission_id: int,
    payload: GradeRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> SubmissionRead:
    submission = get_submission_or_404(db, submission_id)
    assignment = get_assignment_or_404(db, submission.assignment_id)
    require_assignment_teacher(db, assignment, teacher)
    if submission.status not in {"submitted", "graded"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="学生尚未重新提交，不能批改",
        )
    submission.score = payload.score
    submission.feedback = payload.feedback
    submission.status = "graded"
    submission.graded_at = _now()
    submission.return_reason = None
    db.commit()
    db.refresh(submission)
    return _submission_read(db, submission)


@router.post(
    "/submissions/{submission_id}/return",
    response_model=SubmissionRead,
)
def return_submission(
    submission_id: int,
    payload: ReturnSubmissionRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> SubmissionRead:
    submission = get_submission_or_404(db, submission_id)
    assignment = get_assignment_or_404(db, submission.assignment_id)
    require_assignment_teacher(db, assignment, teacher)
    if submission.status == "returned":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该提交已经打回，请等待学生重新提交",
        )
    submission.status = "returned"
    submission.score = None
    submission.feedback = None
    submission.graded_at = None
    submission.return_reason = payload.reason
    db.commit()
    db.refresh(submission)
    return _submission_read(db, submission)


@router.get(
    "/assignments/{assignment_id}/statistics",
    response_model=AssignmentStatistics,
)
def assignment_statistics(
    assignment_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> AssignmentStatistics:
    assignment = get_assignment_or_404(db, assignment_id)
    require_assignment_teacher(db, assignment, teacher)
    target_grades = list(assignment.target_grades or [])
    if target_grades:
        eligible_users = db.scalars(
            select(User)
            .where(User.role == "student")
            .order_by(User.id)
        ).all()
        users = [
            user
            for user in eligible_users
            if student_has_grade(user, target_grades)
        ]
        submissions = db.scalars(
            select(Submission).where(Submission.assignment_id == assignment.id)
        ).all()
        submission_by_student = {
            submission.student_id: submission for submission in submissions
        }
        rows = [
            (
                user.id,
                user.name,
                user.phone,
                submission_by_student.get(user.id),
            )
            for user in users
        ]
    else:
        rows = db.execute(
            select(
                User.id,
                User.name,
                User.phone,
                Submission,
            )
            .join(ClassMember, ClassMember.user_id == User.id)
            .outerjoin(
                Submission,
                (Submission.student_id == User.id)
                & (Submission.assignment_id == assignment.id),
            )
            .where(ClassMember.class_id == assignment.class_id)
            .order_by(User.id)
        ).all()
    now = _now()
    students: list[StudentSubmissionState] = []
    submitted_count = 0
    graded_count = 0
    returned_count = 0
    overdue_count = 0
    for user_id, name, phone, submission in rows:
        if submission is None:
            state = "overdue" if utc_aware(assignment.due_at) <= now else "not_submitted"
            if state == "overdue":
                overdue_count += 1
            status_value = state
            submission_id = None
            score = None
            submitted_at = None
        else:
            submitted_count += 1
            if submission.status == "graded":
                graded_count += 1
            elif submission.status == "returned":
                returned_count += 1
            status_value = submission.status
            submission_id = submission.id
            score = submission.score
            submitted_at = submission.submitted_at
        students.append(
            StudentSubmissionState(
                student_id=user_id,
                student_name=name,
                phone=phone,
                status=status_value,
                submission_id=submission_id,
                score=score,
                submitted_at=submitted_at,
            )
        )
    total = len(rows)
    return AssignmentStatistics(
        assignment_id=assignment.id,
        title=assignment.title,
        due_at=assignment.due_at,
        is_overdue=utc_aware(assignment.due_at) <= now,
        total_students=total,
        submitted_count=submitted_count,
        graded_count=graded_count,
        returned_count=returned_count,
        not_submitted_count=total - submitted_count,
        overdue_count=overdue_count,
        completion_rate=round(submitted_count / total * 100, 2) if total else 0.0,
        students=students,
    )
