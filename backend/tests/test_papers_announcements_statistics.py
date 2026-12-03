from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def _register(
    client: TestClient,
    phone: str,
    role: str = "teacher",
    grades: list[str] | None = None,
) -> str:
    response = client.post(
        "/api/auth/register",
        json={
            "phone": phone,
            "password": "Student123" if role == "student" else "Teacher123",
            "name": "测试老师" if role == "teacher" else "测试学生",
            "role": role,
            "grades": grades
            or (
                ["高一", "高二", "高三"]
                if role == "teacher"
                else ["高二"]
            ),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _class_and_student(
    client: TestClient,
    teacher_token: str,
    student_token: str,
) -> dict[str, object]:
    classroom = client.post(
        "/api/classes",
        headers=_headers(teacher_token),
        json={"name": "初二物理班", "subject": "物理", "grade": "八年级"},
    ).json()
    response = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": classroom["invite_code"]},
    )
    assert response.status_code == 201
    return classroom


def test_paper_library_upload_filter_favorite_download_and_delete(client: TestClient) -> None:
    teacher_token = _register(client, "13920000001")
    student_token = _register(client, "13920000002", "student")
    classroom = _class_and_student(client, teacher_token, student_token)

    upload = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={
            "title": "力学单元测试",
            "subject": "物理",
            "grade": "高二",
            "tags": "力学,月考",
        },
        files={"file": ("力学试卷.pdf", PDF_BYTES, "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    paper = upload.json()
    assert paper["tags"] == ["力学", "月考"]
    assert paper["file_size"] == len(PDF_BYTES)

    listing = client.get(
        "/api/papers?subject=物理&tag=月考&q=力学",
        headers=_headers(student_token),
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert listing.json()[0]["is_favorited"] is False

    tag_search = client.get(
        "/api/papers?q=月考",
        headers=_headers(student_token),
    )
    assert tag_search.status_code == 200
    assert [item["id"] for item in tag_search.json()] == [paper["id"]]

    favorite = client.post(
        f"/api/papers/{paper['id']}/favorite",
        headers=_headers(student_token),
    )
    duplicate = client.post(
        f"/api/papers/{paper['id']}/favorite",
        headers=_headers(student_token),
    )
    favorites = client.get("/api/favorites", headers=_headers(student_token))
    download = client.get(
        f"/api/papers/{paper['id']}/download",
        headers=_headers(student_token),
    )
    unauthorized_download = client.get(f"/api/papers/{paper['id']}/download")

    assert favorite.status_code == 200
    assert favorite.json()["is_favorited"] is True
    assert duplicate.status_code == 200
    assert len(favorites.json()) == 1
    assert download.status_code == 200
    assert download.content == PDF_BYTES
    assert unauthorized_download.status_code == 401

    student_upload = client.post(
        "/api/papers",
        headers=_headers(student_token),
        data={"title": "越权上传", "subject": "物理", "grade": "高二"},
        files={"file": ("x.pdf", PDF_BYTES, "application/pdf")},
    )
    assert student_upload.status_code == 403

    delete = client.delete(
        f"/api/papers/{paper['id']}",
        headers=_headers(teacher_token),
    )
    assert delete.status_code == 204
    assert client.get(
        f"/api/papers/{paper['id']}",
        headers=_headers(student_token),
    ).status_code == 404


def test_paper_rejects_forbidden_type_and_invalid_signature(client: TestClient) -> None:
    teacher_token = _register(client, "13920000011")

    forbidden = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={"title": "脚本", "subject": "信息", "grade": "高二"},
        files={"file": ("bad.exe", b"MZ", "application/octet-stream")},
    )
    invalid_pdf = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={"title": "假 PDF", "subject": "物理", "grade": "高二"},
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
    )

    assert forbidden.status_code == 415
    assert invalid_pdf.status_code == 415


def test_paper_library_enforces_teacher_and_student_grade_scope(
    client: TestClient,
) -> None:
    full_teacher_token = _register(client, "13920000021")
    limited_teacher_token = _register(
        client,
        "13920000022",
        grades=["高一", "高二"],
    )
    other_grade_student_token = _register(
        client,
        "13920000023",
        "student",
        grades=["高三"],
    )
    target_student_token = _register(
        client,
        "13920000024",
        "student",
        grades=["高二"],
    )

    outside_scope = client.post(
        "/api/papers",
        headers=_headers(limited_teacher_token),
        data={"title": "高三冲刺卷", "subject": "数学", "grade": "高三"},
        files={"file": ("高三冲刺卷.pdf", PDF_BYTES, "application/pdf")},
    )
    assert outside_scope.status_code == 403

    target_paper = client.post(
        "/api/papers",
        headers=_headers(full_teacher_token),
        data={"title": "高二期中卷", "subject": "数学", "grade": "高二"},
        files={"file": ("高二期中卷.pdf", PDF_BYTES, "application/pdf")},
    )
    assert target_paper.status_code == 201, target_paper.text
    paper_id = target_paper.json()["id"]

    other_listing = client.get(
        "/api/papers",
        headers=_headers(other_grade_student_token),
    )
    target_listing = client.get(
        "/api/papers",
        headers=_headers(target_student_token),
    )
    hidden_detail = client.get(
        f"/api/papers/{paper_id}",
        headers=_headers(other_grade_student_token),
    )
    hidden_download = client.get(
        f"/api/papers/{paper_id}/download",
        headers=_headers(other_grade_student_token),
    )
    hidden_favorite = client.post(
        f"/api/papers/{paper_id}/favorite",
        headers=_headers(other_grade_student_token),
    )
    hidden_filter = client.get(
        "/api/papers?grade=高二",
        headers=_headers(other_grade_student_token),
    )

    assert other_listing.status_code == 200
    assert other_listing.json() == []
    assert [item["id"] for item in target_listing.json()] == [paper_id]
    assert hidden_detail.status_code == 403
    assert hidden_download.status_code == 403
    assert hidden_favorite.status_code == 403
    assert hidden_filter.status_code == 403

    own_paper = client.post(
        "/api/papers",
        headers=_headers(limited_teacher_token),
        data={"title": "高一函数卷", "subject": "数学", "grade": "高一"},
        files={"file": ("高一函数卷.pdf", PDF_BYTES, "application/pdf")},
    )
    assert own_paper.status_code == 201, own_paper.text
    moved_outside_scope = client.patch(
        f"/api/papers/{own_paper.json()['id']}",
        headers=_headers(limited_teacher_token),
        json={"grade": "高三"},
    )
    assert moved_outside_scope.status_code == 403


def test_original_uploader_keeps_historical_paper_access_after_grade_change(
    client: TestClient,
) -> None:
    uploader_token = _register(client, "13920000025")
    other_teacher_token = _register(
        client,
        "13920000026",
        grades=["高一"],
    )
    upload = client.post(
        "/api/papers",
        headers=_headers(uploader_token),
        data={"title": "高二历史卷", "subject": "数学", "grade": "高二"},
        files={"file": ("高二历史卷.pdf", PDF_BYTES, "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    paper_id = upload.json()["id"]

    changed = client.patch(
        "/api/auth/me",
        headers=_headers(uploader_token),
        json={"grades": ["高一"]},
    )
    listing = client.get("/api/papers", headers=_headers(uploader_token))
    detail = client.get(f"/api/papers/{paper_id}", headers=_headers(uploader_token))
    download = client.get(
        f"/api/papers/{paper_id}/download",
        headers=_headers(uploader_token),
    )
    updated = client.patch(
        f"/api/papers/{paper_id}",
        headers=_headers(uploader_token),
        json={"title": "高二历史卷（已归档）"},
    )
    other_detail = client.get(
        f"/api/papers/{paper_id}",
        headers=_headers(other_teacher_token),
    )

    assert changed.status_code == 200
    assert [paper["id"] for paper in listing.json()] == [paper_id]
    assert detail.status_code == 200
    assert download.status_code == 200
    assert updated.status_code == 200
    assert updated.json()["title"] == "高二历史卷（已归档）"
    assert other_detail.status_code == 403

    deleted = client.delete(
        f"/api/papers/{paper_id}",
        headers=_headers(uploader_token),
    )
    assert deleted.status_code == 204


def test_announcements_are_class_scoped_and_only_teacher_can_manage(
    client: TestClient,
) -> None:
    teacher_token = _register(client, "13930000001")
    student_token = _register(client, "13930000002", "student")
    outsider_token = _register(client, "13930000003", "student")
    classroom = _class_and_student(client, teacher_token, student_token)

    created = client.post(
        f"/api/classes/{classroom['id']}/announcements",
        headers=_headers(teacher_token),
        json={"title": "周末安排", "content": "周六上午补课"},
    )
    assert created.status_code == 201
    announcement = created.json()

    visible = client.get(
        f"/api/classes/{classroom['id']}/announcements",
        headers=_headers(student_token),
    )
    hidden = client.get(
        f"/api/classes/{classroom['id']}/announcements",
        headers=_headers(outsider_token),
    )
    student_create = client.post(
        f"/api/classes/{classroom['id']}/announcements",
        headers=_headers(student_token),
        json={"title": "越权", "content": "不能发布"},
    )
    assert visible.status_code == 200
    assert visible.json()[0]["title"] == "周末安排"
    assert hidden.status_code == 403
    assert student_create.status_code == 403

    updated = client.patch(
        f"/api/announcements/{announcement['id']}",
        headers=_headers(teacher_token),
        json={"content": "周六上午 9 点补课"},
    )
    assert updated.status_code == 200
    assert updated.json()["content"] == "周六上午 9 点补课"

    assert client.delete(
        f"/api/announcements/{announcement['id']}",
        headers=_headers(teacher_token),
    ).status_code == 204


def test_global_announcements_are_scoped_and_preserve_paragraphs(
    client: TestClient,
) -> None:
    teacher_token = _register(client, "13930000011")
    student_token = _register(client, "13930000012", "student")
    visible_class = _class_and_student(client, teacher_token, student_token)
    hidden_class = client.post(
        "/api/classes",
        headers=_headers(teacher_token),
        json={"name": "未加入班级", "subject": "化学", "grade": "九年级"},
    ).json()

    first = client.post(
        f"/api/classes/{visible_class['id']}/announcements",
        headers=_headers(teacher_token),
        json={
            "title": "可见公告",
            "content": "第一段\r\n第二段\n\n第三段",
        },
    )
    second = client.post(
        f"/api/classes/{hidden_class['id']}/announcements",
        headers=_headers(teacher_token),
        json={"title": "不可见公告", "content": "只属于未加入班级"},
    )
    student_announcements = client.get(
        "/api/announcements",
        headers=_headers(student_token),
    )
    teacher_announcements = client.get(
        "/api/announcements",
        headers=_headers(teacher_token),
    )
    forbidden_filter = client.get(
        f"/api/announcements?class_id={hidden_class['id']}",
        headers=_headers(student_token),
    )

    assert first.status_code == 201
    assert first.json()["content"] == "第一段\n第二段\n\n第三段"
    assert second.status_code == 201
    assert student_announcements.status_code == 200
    assert [item["title"] for item in student_announcements.json()] == ["可见公告"]
    assert teacher_announcements.status_code == 200
    assert {item["title"] for item in teacher_announcements.json()} == {
        "可见公告",
        "不可见公告",
    }
    assert forbidden_filter.status_code == 403


def test_dashboard_and_class_statistics(client: TestClient) -> None:
    teacher_token = _register(client, "13940000001")
    student_token = _register(client, "13940000002", "student")
    classroom = _class_and_student(client, teacher_token, student_token)
    due_at = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    assignment_response = client.post(
        f"/api/classes/{classroom['id']}/assignments",
        headers=_headers(teacher_token),
        data={"title": "统计测试", "content": "完成", "due_at": due_at},
    )
    assert assignment_response.status_code == 201
    assignment = assignment_response.json()
    client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "已提交"},
        files=[],
    )

    teacher_dashboard = client.get("/api/dashboard", headers=_headers(teacher_token))
    student_dashboard = client.get("/api/dashboard", headers=_headers(student_token))
    class_stats = client.get(
        f"/api/classes/{classroom['id']}/statistics",
        headers=_headers(teacher_token),
    )

    assert teacher_dashboard.status_code == 200
    assert teacher_dashboard.json()["pending_grading_count"] == 1
    assert teacher_dashboard.json()["class_count"] == 1
    assert student_dashboard.status_code == 200
    assert student_dashboard.json()["todo_assignments"] == []
    assert class_stats.status_code == 200
    assert class_stats.json()["submitted_count"] == 1
    assert class_stats.json()["pending_grading_count"] == 1
    assert class_stats.json()["completion_rate"] == 100.0


def test_dashboard_due_soon_count_is_not_limited_by_todo_list(
    client: TestClient,
) -> None:
    teacher_token = _register(client, "13940000031")
    student_token = _register(client, "13940000032", "student")
    classroom = _class_and_student(client, teacher_token, student_token)

    for index in range(9):
        due_at = (
            datetime.now(timezone.utc) + timedelta(hours=index + 1)
        ).isoformat()
        created = client.post(
            f"/api/classes/{classroom['id']}/assignments",
            headers=_headers(teacher_token),
            data={
                "title": f"临近截止作业 {index + 1}",
                "content": "完成练习",
                "due_at": due_at,
            },
        )
        assert created.status_code == 201, created.text

    teacher_dashboard = client.get(
        "/api/dashboard",
        headers=_headers(teacher_token),
    )
    student_dashboard = client.get(
        "/api/dashboard",
        headers=_headers(student_token),
    )

    assert teacher_dashboard.status_code == 200
    assert teacher_dashboard.json()["due_soon_count"] == 9
    assert len(teacher_dashboard.json()["todo_assignments"]) == 8
    assert student_dashboard.status_code == 200
    assert student_dashboard.json()["due_soon_count"] == 9
    assert len(student_dashboard.json()["todo_assignments"]) == 8


def test_uploaded_file_name_cannot_escape_storage_directory(
    client: TestClient,
    isolated_upload_dir,
) -> None:
    teacher_token = _register(client, "13940000011")

    upload = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={"title": "路径安全测试", "subject": "物理", "grade": "高二"},
        files={"file": ("../../evil.pdf", PDF_BYTES, "application/pdf")},
    )

    assert upload.status_code == 201, upload.text
    assert upload.json()["file_name"] == "evil.pdf"
    stored_files = [
        path for path in isolated_upload_dir.rglob("*") if path.is_file()
    ]
    assert len(stored_files) == 1
    assert stored_files[0].is_relative_to(isolated_upload_dir / "papers")


def test_empty_paper_and_announcement_patches_are_rejected(
    client: TestClient,
) -> None:
    teacher_token = _register(client, "13940000021")
    student_token = _register(client, "13940000022", "student")
    classroom = _class_and_student(client, teacher_token, student_token)
    paper = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={"title": "月考卷", "subject": "物理", "grade": "高二"},
        files={"file": ("月考卷.pdf", PDF_BYTES, "application/pdf")},
    ).json()
    announcement = client.post(
        f"/api/classes/{classroom['id']}/announcements",
        headers=_headers(teacher_token),
        json={"title": "调课通知", "content": "周六补课"},
    ).json()

    empty_paper_patch = client.patch(
        f"/api/papers/{paper['id']}",
        headers=_headers(teacher_token),
        json={},
    )
    empty_announcement_patch = client.patch(
        f"/api/announcements/{announcement['id']}",
        headers=_headers(teacher_token),
        json={},
    )

    assert empty_paper_patch.status_code == 422
    assert empty_announcement_patch.status_code == 422
