from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.models import Assignment


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"test-image"


def _register(client: TestClient, phone: str, role: str = "teacher") -> tuple[str, int]:
    response = client.post(
        "/api/auth/register",
        json={
            "phone": phone,
            "password": "Student123" if role == "student" else "Teacher123",
            "name": "测试老师" if role == "teacher" else "测试学生",
            "role": role,
            "grades": (
                ["高一", "高二", "高三"]
                if role == "teacher"
                else ["高二"]
            ),
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["id"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_class(client: TestClient, token: str) -> dict[str, object]:
    response = client.post(
        "/api/classes",
        headers=_headers(token),
        json={"name": "初一数学 A 班", "subject": "数学", "grade": "七年级"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _join_class(
    client: TestClient,
    token: str,
    invite_code: str,
) -> None:
    response = client.post(
        "/api/classes/join",
        headers=_headers(token),
        json={"invite_code": invite_code},
    )
    assert response.status_code == 201, response.text


def _create_assignment(
    client: TestClient,
    token: str,
    class_id: int,
    *,
    with_image: bool = False,
    content: str = "完成课本第 1 到 5 题",
) -> dict[str, object]:
    due_at = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    data = {
        "title": "第一章练习",
        "content": content,
        "due_at": due_at,
    }
    files = None
    if with_image:
        files = [("files", ("题目.png", PNG_BYTES, "image/png"))]
    response = client.post(
        f"/api/classes/{class_id}/assignments",
        headers=_headers(token),
        data=data,
        files=files,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _submit(
    client: TestClient,
    token: str,
    assignment_id: int,
    *,
    content: str = "已完成",
    count: int = 1,
) -> dict[str, object]:
    files = [
        ("images", (f"第{index}.png", PNG_BYTES, "image/png"))
        for index in range(count)
    ]
    response = client.post(
        f"/api/assignments/{assignment_id}/submissions",
        headers=_headers(token),
        data={"content": content},
        files=files,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_assignment_submission_grading_and_return_round_trip(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000001")
    student_token, student_id = _register(client, "13910000002", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(
        client,
        teacher_token,
        int(classroom["id"]),
        with_image=True,
    )

    student_list = client.get(
        f"/api/classes/{classroom['id']}/assignments",
        headers=_headers(student_token),
    )
    assert student_list.status_code == 200
    assert student_list.json()[0]["my_submission_status"] is None
    assert student_list.json()[0]["attachments"][0]["file_name"] == "题目.png"

    submission = _submit(client, student_token, int(assignment["id"]))
    assert submission["student_id"] == student_id
    assert submission["status"] == "submitted"
    assert len(submission["images"]) == 1
    assert submission["images"][0]["download_url"].startswith("/api/submissions/")

    teacher_submissions = client.get(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(teacher_token),
    )
    assert teacher_submissions.status_code == 200
    assert len(teacher_submissions.json()) == 1

    graded = client.post(
        f"/api/submissions/{submission['id']}/grade",
        headers=_headers(teacher_token),
        json={"score": 88, "feedback": "步骤清楚"},
    )
    assert graded.status_code == 200
    assert graded.json()["status"] == "graded"
    assert graded.json()["score"] == 88

    modify_after_grade = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "改一下"},
        files=[],
    )
    assert modify_after_grade.status_code == 409

    returned = client.post(
        f"/api/submissions/{submission['id']}/return",
        headers=_headers(teacher_token),
        json={"reason": "请补充第 3 题过程"},
    )
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"
    assert returned.json()["return_reason"] == "请补充第 3 题过程"
    assert returned.json()["score"] is None

    resubmitted = _submit(
        client,
        student_token,
        int(assignment["id"]),
        content="补充了第 3 题过程",
    )
    assert resubmitted["status"] == "submitted"
    assert resubmitted["return_reason"] == "请补充第 3 题过程"
    assert resubmitted["submitted_at"] != submission["submitted_at"]

    my_submission = client.get(
        f"/api/assignments/{assignment['id']}/submission",
        headers=_headers(student_token),
    )
    assert my_submission.status_code == 200
    assert my_submission.json()["content"] == "补充了第 3 题过程"

    statistics = client.get(
        f"/api/assignments/{assignment['id']}/statistics",
        headers=_headers(teacher_token),
    )
    assert statistics.status_code == 200
    assert statistics.json()["total_students"] == 1
    assert statistics.json()["submitted_count"] == 1
    assert statistics.json()["not_submitted_count"] == 0
    assert statistics.json()["completion_rate"] == 100.0


def test_assignment_and_submission_permissions_are_enforced(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000011")
    other_teacher_token, _other_teacher_id = _register(client, "13910000012")
    student_token, _student_id = _register(client, "13910000013", "student")
    outsider_token, _outsider_id = _register(client, "13910000014", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(client, teacher_token, int(classroom["id"]))
    submission = _submit(client, student_token, int(assignment["id"]))

    assert client.post(
        f"/api/classes/{classroom['id']}/assignments",
        headers=_headers(student_token),
        data={"title": "越权作业", "content": "", "due_at": "2099-01-01T00:00:00Z"},
    ).status_code == 403
    assert client.get(
        f"/api/assignments/{assignment['id']}",
        headers=_headers(outsider_token),
    ).status_code == 403
    assert client.get(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(other_teacher_token),
    ).status_code == 403
    assert client.get(
        f"/api/submissions/{submission['id']}",
        headers=_headers(outsider_token),
    ).status_code == 403
    assert client.post(
        f"/api/submissions/{submission['id']}/grade",
        headers=_headers(student_token),
        json={"score": 100},
    ).status_code == 403


def test_assignment_and_submission_preserve_paragraph_breaks(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000015")
    student_token, _student_id = _register(client, "13910000016", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))

    assignment = _create_assignment(
        client,
        teacher_token,
        int(classroom["id"]),
        content="第一段\r\n第二段\n\n第三段\r",
    )
    submission = _submit(
        client,
        student_token,
        int(assignment["id"]),
        content="步骤一\r\n步骤二\n\n结论",
    )
    detail = client.get(
        f"/api/assignments/{assignment['id']}",
        headers=_headers(student_token),
    )

    assert assignment["content"] == "第一段\n第二段\n\n第三段"
    assert submission["content"] == "步骤一\n步骤二\n\n结论"
    assert detail.status_code == 200
    assert detail.json()["content"] == "第一段\n第二段\n\n第三段"
    assert detail.json()["my_submission"]["content"] == "步骤一\n步骤二\n\n结论"


def test_submission_upload_limits_and_validation(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000021")
    student_token, _student_id = _register(client, "13910000022", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(client, teacher_token, int(classroom["id"]))

    too_many = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "十张图"},
        files=[
            ("images", (f"{index}.png", PNG_BYTES, "image/png"))
            for index in range(10)
        ],
    )
    assert too_many.status_code == 422

    oversized = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "大图"},
        files=[
            (
                "images",
                (
                    "大图.png",
                    b"\x89PNG\r\n\x1a\n" + b"x" * (2 * 1024 * 1024),
                    "image/png",
                ),
            )
        ],
    )
    assert oversized.status_code == 413

    unsupported = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "不支持"},
        files=[("images", ("x.svg", b"<svg />", "image/svg+xml"))],
    )
    assert unsupported.status_code == 415

    empty = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": ""},
        files=[],
    )
    assert empty.status_code == 422


def test_assignment_attachment_download_requires_class_access(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000031")
    student_token, _student_id = _register(client, "13910000032", "student")
    outsider_token, _outsider_id = _register(client, "13910000033", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(
        client,
        teacher_token,
        int(classroom["id"]),
        with_image=True,
    )

    allowed = client.get(
        f"/api/assignments/{assignment['id']}/attachments/0",
        headers=_headers(student_token),
    )
    denied = client.get(
        f"/api/assignments/{assignment['id']}/attachments/0",
        headers=_headers(outsider_token),
    )

    assert allowed.status_code == 200
    assert allowed.content == PNG_BYTES
    assert denied.status_code == 403


def test_assignment_datetimes_are_returned_as_explicit_utc(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000041")
    classroom = _create_class(client, teacher_token)
    due_at = (
        datetime.now(timezone(timedelta(hours=8))) + timedelta(days=2)
    ).isoformat()

    response = client.post(
        f"/api/classes/{classroom['id']}/assignments",
        headers=_headers(teacher_token),
        data={"title": "时区测试", "content": "", "due_at": due_at},
    )

    assert response.status_code == 201, response.text
    assignment = response.json()
    returned_due = datetime.fromisoformat(
        assignment["due_at"].replace("Z", "+00:00")
    )
    returned_created = datetime.fromisoformat(
        assignment["created_at"].replace("Z", "+00:00")
    )
    assert returned_due.utcoffset() == timedelta(0)
    assert returned_created.utcoffset() == timedelta(0)


def test_deleting_assignment_removes_attachments_and_submission_images(
    client: TestClient,
    isolated_upload_dir,
) -> None:
    teacher_token, _teacher_id = _register(client, "13910000051")
    student_token, _student_id = _register(client, "13910000052", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(
        client,
        teacher_token,
        int(classroom["id"]),
        with_image=True,
    )
    _submit(client, student_token, int(assignment["id"]))
    assert len([path for path in isolated_upload_dir.rglob("*") if path.is_file()]) == 2

    deleted = client.delete(
        f"/api/assignments/{assignment['id']}",
        headers=_headers(teacher_token),
    )

    assert deleted.status_code == 204
    assert [path for path in isolated_upload_dir.rglob("*") if path.is_file()] == []


def test_returned_submission_can_be_resubmitted_after_deadline(
    client: TestClient,
    db_engine,
) -> None:
    teacher_token, _teacher_id = _register(client, "13910000061")
    student_token, _student_id = _register(client, "13910000062", "student")
    late_student_token, _late_student_id = _register(client, "13910000063", "student")
    classroom = _create_class(client, teacher_token)
    _join_class(client, student_token, str(classroom["invite_code"]))
    _join_class(client, late_student_token, str(classroom["invite_code"]))
    assignment = _create_assignment(client, teacher_token, int(classroom["id"]))
    submission = _submit(client, student_token, int(assignment["id"]))

    testing_session = sessionmaker(bind=db_engine, expire_on_commit=False)
    with testing_session() as db:
        stored_assignment = db.get(Assignment, int(assignment["id"]))
        assert stored_assignment is not None
        stored_assignment.due_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    late_submit = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(late_student_token),
        data={"content": "截止后提交"},
        files=[],
    )
    assert late_submit.status_code == 409

    returned = client.post(
        f"/api/submissions/{submission['id']}/return",
        headers=_headers(teacher_token),
        json={"reason": "请补充过程"},
    )
    assert returned.status_code == 200
    assert client.post(
        f"/api/submissions/{submission['id']}/return",
        headers=_headers(teacher_token),
        json={"reason": "重复打回"},
    ).status_code == 409
    assert client.post(
        f"/api/submissions/{submission['id']}/grade",
        headers=_headers(teacher_token),
        json={"score": 90},
    ).status_code == 409

    resubmitted = client.post(
        f"/api/assignments/{assignment['id']}/submissions",
        headers=_headers(student_token),
        data={"content": "截止后按老师要求重交"},
        files=[],
    )
    assert resubmitted.status_code == 201
    assert resubmitted.json()["status"] == "submitted"


def test_empty_assignment_patch_is_rejected(client: TestClient) -> None:
    teacher_token, _teacher_id = _register(client, "13910000071")
    classroom = _create_class(client, teacher_token)
    assignment = _create_assignment(client, teacher_token, int(classroom["id"]))

    response = client.patch(
        f"/api/assignments/{assignment['id']}",
        headers=_headers(teacher_token),
        json={},
    )

    assert response.status_code == 422
