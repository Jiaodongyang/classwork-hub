from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from ..dependencies import CurrentUser, DbSession, TeacherUser
from ..grade_scope import ordered_grades, require_teacher_grade_scope
from ..models import Favorite, Paper, User
from ..schemas import FavoriteRead, PaperRead, PaperUpdateRequest
from ..storage import PAPER_POLICY, delete_stored_file, save_upload, stored_file_path


router = APIRouter(tags=["试卷库"])


def _paper_read(
    paper: Paper,
    *,
    uploader_name: str,
    is_favorited: bool,
) -> PaperRead:
    return PaperRead(
        id=paper.id,
        title=paper.title,
        subject=paper.subject,
        grade=paper.grade,
        tags=list(paper.tags or []),
        file_name=paper.file_name,
        mime_type=paper.mime_type,
        file_size=paper.file_size,
        uploader_id=paper.uploader_id,
        uploader_name=uploader_name,
        download_url=f"/api/papers/{paper.id}/download",
        is_favorited=is_favorited,
        created_at=paper.created_at,
    )


def _paper_with_uploader(db: DbSession, paper: Paper, user_id: int) -> PaperRead:
    uploader_name = db.scalar(select(User.name).where(User.id == paper.uploader_id))
    favorite = db.scalar(
        select(Favorite.id).where(
            Favorite.user_id == user_id,
            Favorite.paper_id == paper.id,
        )
    )
    return _paper_read(
        paper,
        uploader_name=uploader_name or "",
        is_favorited=favorite is not None,
    )


def _accessible_grades(user: User) -> list[str]:
    return ordered_grades(list(user.grades or []))


def _require_paper_access(paper: Paper, user: User) -> None:
    if paper.uploader_id == user.id:
        return
    allowed_grades = _accessible_grades(user)
    if not allowed_grades:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="请先在账号资料中设置年级",
        )
    if paper.grade not in allowed_grades:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="这份试卷不属于你当前管理的年级",
        )


def _normalize_required(value: str, *, label: str, max_length: int) -> str:
    normalized = " ".join(value.split())
    if len(normalized) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label}至少需要 2 个字符",
        )
    if len(normalized) > max_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label}不能超过 {max_length} 个字符",
        )
    return normalized


def _parse_tags(raw: str | None) -> list[str]:
    tags: list[str] = []
    for item in (raw or "").replace("，", ",").split(","):
        clean = " ".join(item.split())
        if not clean:
            continue
        if len(clean) > 20:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="单个标签不能超过 20 个字符",
            )
        if clean not in tags:
            tags.append(clean)
    if len(tags) > 20:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="最多填写 20 个标签",
        )
    return tags


@router.post("/papers", response_model=PaperRead, status_code=status.HTTP_201_CREATED)
async def upload_paper(
    teacher: TeacherUser,
    db: DbSession,
    title: Annotated[str, Form()],
    subject: Annotated[str, Form()],
    grade: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    tags: Annotated[str | None, Form()] = None,
) -> PaperRead:
    clean_title = _normalize_required(title, label="试卷标题", max_length=160)
    clean_subject = _normalize_required(subject, label="学科", max_length=40)
    clean_grade = _normalize_required(grade, label="年级", max_length=40)
    clean_grade = require_teacher_grade_scope(teacher, [clean_grade])[0]
    saved = await save_upload(file, policy=PAPER_POLICY)
    paper = Paper(
        uploader_id=teacher.id,
        title=clean_title,
        subject=clean_subject,
        grade=clean_grade,
        tags=_parse_tags(tags),
        file_name=str(saved["file_name"]),
        storage_path=str(saved["storage_path"]),
        mime_type=str(saved["mime_type"]),
        file_size=int(saved["size"]),
    )
    db.add(paper)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        delete_stored_file(str(saved["storage_path"]))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="试卷保存失败，请稍后重试",
        ) from None
    db.refresh(paper)
    return _paper_read(paper, uploader_name=teacher.name, is_favorited=False)


@router.get("/papers", response_model=list[PaperRead])
def list_papers(
    current_user: CurrentUser,
    db: DbSession,
    q: str | None = None,
    subject: str | None = None,
    grade: str | None = None,
    tag: str | None = None,
) -> list[PaperRead]:
    allowed_grades = _accessible_grades(current_user)
    if not allowed_grades:
        return []
    requested_grade = (grade or "").strip()
    if (
        requested_grade
        and current_user.role != "teacher"
        and requested_grade not in allowed_grades
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="不能查看其他年级的试卷",
        )

    statement = (
        select(Paper, User.name, Favorite.id)
        .join(User, User.id == Paper.uploader_id)
        .outerjoin(
            Favorite,
            (Favorite.paper_id == Paper.id)
            & (Favorite.user_id == current_user.id),
        )
    )
    if current_user.role == "teacher":
        statement = statement.where(
            or_(
                Paper.grade.in_(allowed_grades),
                Paper.uploader_id == current_user.id,
            )
        )
    else:
        statement = statement.where(Paper.grade.in_(allowed_grades))
    if subject:
        statement = statement.where(Paper.subject == subject.strip())
    if requested_grade:
        statement = statement.where(Paper.grade == requested_grade)
    statement = statement.order_by(Paper.created_at.desc(), Paper.id.desc())
    rows = db.execute(statement).all()
    clean_tag = (tag or "").strip()
    clean_query = (q or "").strip().casefold()
    result: list[PaperRead] = []
    for paper, uploader_name, favorite_id in rows:
        if clean_tag and clean_tag not in (paper.tags or []):
            continue
        if clean_query:
            searchable = [paper.title, paper.subject, *(paper.tags or [])]
            if not any(clean_query in value.casefold() for value in searchable):
                continue
        result.append(
            _paper_read(
                paper,
                uploader_name=uploader_name,
                is_favorited=favorite_id is not None,
            )
        )
    return result


@router.get("/papers/{paper_id}", response_model=PaperRead)
def get_paper(
    paper_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> PaperRead:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="试卷不存在",
        )
    _require_paper_access(paper, current_user)
    return _paper_with_uploader(db, paper, current_user.id)


@router.patch("/papers/{paper_id}", response_model=PaperRead)
def update_paper(
    paper_id: int,
    payload: PaperUpdateRequest,
    teacher: TeacherUser,
    db: DbSession,
) -> PaperRead:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="试卷不存在",
        )
    if paper.uploader_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有上传老师可以修改这份试卷",
        )
    if payload.title is not None:
        paper.title = _normalize_required(payload.title, label="试卷标题", max_length=160)
    if payload.subject is not None:
        paper.subject = _normalize_required(payload.subject, label="学科", max_length=40)
    if payload.grade is not None:
        requested_grade = _normalize_required(
            payload.grade,
            label="年级",
            max_length=40,
        )
        if requested_grade != paper.grade:
            paper.grade = require_teacher_grade_scope(
                teacher,
                [requested_grade],
            )[0]
    if payload.tags is not None:
        paper.tags = payload.tags
    db.commit()
    db.refresh(paper)
    return _paper_with_uploader(db, paper, teacher.id)


@router.delete(
    "/papers/{paper_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_paper(
    paper_id: int,
    teacher: TeacherUser,
    db: DbSession,
) -> Response:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="试卷不存在",
        )
    if paper.uploader_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有上传老师可以删除这份试卷",
        )
    storage_path = paper.storage_path
    db.delete(paper)
    db.commit()
    delete_stored_file(storage_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/papers/{paper_id}/download")
def download_paper(
    paper_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> FileResponse:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="试卷不存在",
        )
    _require_paper_access(paper, current_user)
    return FileResponse(
        stored_file_path(paper.storage_path),
        media_type=paper.mime_type,
        filename=paper.file_name,
    )


@router.post("/papers/{paper_id}/favorite", response_model=PaperRead)
def favorite_paper(
    paper_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> PaperRead:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="试卷不存在",
        )
    _require_paper_access(paper, current_user)
    existing = db.scalar(
        select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.paper_id == paper.id,
        )
    )
    if existing is None:
        db.add(Favorite(user_id=current_user.id, paper_id=paper.id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    return _paper_with_uploader(db, paper, current_user.id)


@router.delete(
    "/papers/{paper_id}/favorite",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def unfavorite_paper(
    paper_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    favorite = db.scalar(
        select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.paper_id == paper_id,
        )
    )
    if favorite is not None:
        db.delete(favorite)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/favorites", response_model=list[FavoriteRead])
def list_favorites(
    current_user: CurrentUser,
    db: DbSession,
) -> list[FavoriteRead]:
    allowed_grades = _accessible_grades(current_user)
    if not allowed_grades:
        return []
    rows = db.execute(
        select(Favorite, Paper, User.name)
        .join(Paper, Paper.id == Favorite.paper_id)
        .join(User, User.id == Paper.uploader_id)
        .where(
            Favorite.user_id == current_user.id,
            Paper.grade.in_(allowed_grades),
        )
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    ).all()
    return [
        FavoriteRead(
            paper=_paper_read(
                paper,
                uploader_name=uploader_name,
                is_favorited=True,
            ),
            created_at=favorite.created_at,
        )
        for favorite, paper, uploader_name in rows
    ]
