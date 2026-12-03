from __future__ import annotations

import mimetypes
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status

from .config import UPLOAD_DIR


MAX_IMAGE_SIZE = 2 * 1024 * 1024
MAX_NON_IMAGE_SIZE = 20 * 1024 * 1024
MAX_SUBMISSION_IMAGES = 9
CHUNK_SIZE = 64 * 1024

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ASSIGNMENT_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf", ".docx", ".zip", ".txt"}
PAPER_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf"}

MIME_BY_EXTENSION = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".zip": "application/zip",
    ".txt": "text/plain",
}


@dataclass(frozen=True)
class UploadPolicy:
    category: str
    allowed_extensions: set[str]
    max_files: int


ASSIGNMENT_POLICY = UploadPolicy("assignments", ASSIGNMENT_EXTENSIONS, 9)
SUBMISSION_POLICY = UploadPolicy("submissions", IMAGE_EXTENSIONS, MAX_SUBMISSION_IMAGES)
PAPER_POLICY = UploadPolicy("papers", PAPER_EXTENSIONS, 1)


def utc_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def sanitize_file_name(raw_name: str | None) -> str:
    if not raw_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="上传文件缺少文件名",
        )
    base_name = Path(raw_name.replace("\\", "/")).name
    base_name = re.sub(r"[\x00-\x1f\x7f]", "_", base_name).strip(" .")
    if not base_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="上传文件名无效",
        )
    if len(base_name) > 180:
        stem = Path(base_name).stem[:140]
        suffix = Path(base_name).suffix[:20]
        base_name = f"{stem}{suffix}"
    return base_name


def _extension_for(file_name: str, content_type: str | None) -> str:
    suffix = Path(file_name).suffix.lower()
    if suffix:
        return suffix
    guessed = mimetypes.guess_extension(content_type or "")
    return (guessed or "").lower()


def _expected_mime(extension: str, declared: str | None) -> str:
    inferred = MIME_BY_EXTENSION.get(extension)
    if inferred is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="不支持该文件类型",
        )
    if declared and declared != "application/octet-stream":
        declared_main = declared.split(";", 1)[0].strip().lower()
        if declared_main != inferred:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="文件扩展名与内容类型不一致",
            )
    return inferred


def _looks_like_expected_file(header: bytes, extension: str) -> bool:
    if extension in {".jpg", ".jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if extension == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".gif":
        return header.startswith((b"GIF87a", b"GIF89a"))
    if extension == ".webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    if extension == ".pdf":
        return header.startswith(b"%PDF-")
    if extension in {".docx", ".zip"}:
        return header.startswith(b"PK\x03\x04")
    if extension == ".txt":
        return b"\x00" not in header[:1024]
    return False


def _safe_relative_path(category: str, extension: str) -> Path:
    now = datetime.now(timezone.utc)
    return Path(category) / str(now.year) / f"{now.month:02d}" / f"{uuid.uuid4().hex}{extension}"


def resolve_storage_path(relative_path: str) -> Path:
    root = UPLOAD_DIR.resolve()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在",
        )
    return candidate


async def save_upload(
    upload: UploadFile,
    *,
    policy: UploadPolicy,
) -> dict[str, Any]:
    file_name = sanitize_file_name(upload.filename)
    extension = _extension_for(file_name, upload.content_type)
    if extension not in policy.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="不支持该文件类型",
        )
    mime_type = _expected_mime(extension, upload.content_type)
    size_limit = MAX_IMAGE_SIZE if extension in IMAGE_EXTENSIONS else MAX_NON_IMAGE_SIZE
    relative_path = _safe_relative_path(policy.category, extension)
    absolute_path = resolve_storage_path(relative_path.as_posix())
    absolute_path.parent.mkdir(parents=True, exist_ok=True)

    total_size = 0
    header = bytearray()
    try:
        with absolute_path.open("wb") as target:
            while chunk := await upload.read(CHUNK_SIZE):
                total_size += len(chunk)
                if total_size > size_limit:
                    limit_text = "2 MB" if size_limit == MAX_IMAGE_SIZE else "20 MB"
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"文件超过 {limit_text} 限制",
                    )
                if len(header) < 1024:
                    header.extend(chunk[: 1024 - len(header)])
                target.write(chunk)
        if total_size == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="不能上传空文件",
            )
        if not _looks_like_expected_file(bytes(header), extension):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="文件内容与扩展名不一致",
            )
    except Exception:
        absolute_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    return {
        "file_name": file_name,
        "storage_path": relative_path.as_posix(),
        "mime_type": mime_type,
        "size": total_size,
    }


def delete_stored_file(relative_path: str) -> None:
    try:
        resolve_storage_path(relative_path).unlink(missing_ok=True)
    except HTTPException:
        return


def attachment_meta(raw: dict[str, Any], download_url: str) -> dict[str, Any]:
    return {
        "file_name": str(raw.get("file_name", "文件")),
        "mime_type": str(raw.get("mime_type", "application/octet-stream")),
        "size": int(raw.get("size", 0)),
        "download_url": download_url,
    }


def stored_file_path(relative_path: str) -> Path:
    path = resolve_storage_path(relative_path)
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在",
        )
    return path
