from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"grade-test"


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(
    client: TestClient,
    *,
    phone: str,
    role: str,
    grades: list[str],
    name: str,
) -> tuple[str, int]:
    response = client.post(
        "/api/auth/register",
        json={
            "phone": phone,
            "password": "Teacher123" if role == "teacher" else "Student123",
            "name": name,
            "role": role,
            "grades": grades,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["id"]


def _create_grade_assignment(
    client: TestClient,
    token: str,
    *,
    target_grades: str = "高二",
    title: str = "高二数学周练",
) -> dict[str, object]:
    response = client.post(
        "/api/grade-assignments",
        headers=_headers(token),
        data={
            "title": title,
            "content": "完成第一单元练习",
            "target_grades": target_grades,
            "due_at": (
                datetime.now(timezone.utc) + timedelta(days=2)
            ).isoformat(),
        },
        files=[("files", ("题目.png", PNG_BYTES, "image/png"))],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _submit(
    client: TestClient,
    token: str,
    assignment_id: int,
    *,
    content: str = "已完成",
) -> dict[str, object]:
    response = client.post(
        f"/api/assignments/{assignment_id}/submissions",
        headers=_headers(token),
        data={"content": content},
        files=[("images", ("答案.png", PNG_BYTES, "image/png"))],
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_grade_assignment_visibility_submission_and_statistics(
    client: TestClient,
) -> None:
    teacher_token, _teacher_id = _register(
        client,
        phone="13920000001",
        role="teacher",
        grades=["高一", "高二", "高三"],
        name="年级老师",
    )
    _, first_student_id = _register(
        client,
        phone="13920000002",
        role="student",
        grades=["高二"],
        name="高二学生",
    )
    student_token, student_id = _register(
        client,
        phone="13920000003",
        role="student",
        grades=["高二"],
        name="高二学生二",
    )
    other_grade_token, _ = _register(
        client,
        phone="13920000004",
        role="student",
        grades=["高一"],
        name="高一学生",
    )

    assignment = _create_grade_assignment(client, teacher_token)
    assignment_id = int(assignment["id"])
    assert assignment["target_grades"] == ["高二"]
    assert assignment["class_name"] == "高二"

    target_list = client.get(
        "/api/grade-assignments",
        headers=_headers(student_token),
    )
    other_list = client.get(
        "/api/grade-assignments",
        headers=_headers(other_grade_token),
    )
    assert target_list.status_code == 200
    assert [item["id"] for item in target_list.json()] == [assignment_id]
    assert other_list.status_code == 200
    assert other_list.json() == []

    denied_detail = client.get(
        f"/api/assignments/{assignment_id}",
        headers=_headers(other_grade_token),
    )
    assert denied_detail.status_code == 403
    assert denied_detail.json()["detail"] == "这份作业不属于你的年级"

    submission = _submit(client, student_token, assignment_id)
    assert submission["student_id"] == student_id

    statistics = client.get(
        f"/api/assignments/{assignment_id}/statistics",
        headers=_headers(teacher_token),
    )
    assert statistics.status_code == 200
    body = statistics.json()
    assert body["total_students"] == 2
    assert body["submitted_count"] == 1
    assert body["not_submitted_count"] == 1
    assert {item["student_id"] for item in body["students"]} == {
        first_student_id,
        student_id,
    }


def test_text_only_resubmission_keeps_existing_images(client: TestClient) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000005",
        role="teacher",
        grades=["高二"],
        name="重交测试老师",
    )
    student_token, _ = _register(
        client,
        phone="13920000006",
        role="student",
        grades=["高二"],
        name="重交测试学生",
    )
    assignment = _create_grade_assignment(client, teacher_token)
    assignment_id = int(assignment["id"])
    first = _submit(client, student_token, assignment_id, content="第一次提交")
    first_image = first["images"][0]

    resubmitted = client.post(
        f"/api/assignments/{assignment_id}/submissions",
        headers=_headers(student_token),
        data={"content": "只修改文字，不重新选择图片"},
        files=[],
    )

    assert resubmitted.status_code == 201, resubmitted.text
    body = resubmitted.json()
    assert body["content"] == "只修改文字，不重新选择图片"
    assert body["images"] == [first_image]
    download = client.get(
        first_image["download_url"],
        headers=_headers(student_token),
    )
    assert download.status_code == 200
    assert download.content == PNG_BYTES


def test_teacher_cannot_publish_outside_managed_grades(client: TestClient) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000011",
        role="teacher",
        grades=["高一", "高二"],
        name="受限老师",
    )

    response = client.post(
        "/api/grade-assignments",
        headers=_headers(teacher_token),
        data={
            "title": "越权作业",
            "content": "",
            "target_grades": "高三",
            "due_at": (
                datetime.now(timezone.utc) + timedelta(days=2)
            ).isoformat(),
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "只能向自己管理的年级发布内容"


def test_grade_announcements_and_dashboard_are_scoped(client: TestClient) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000021",
        role="teacher",
        grades=["高一", "高二", "高三"],
        name="公告老师",
    )
    student_token, _ = _register(
        client,
        phone="13920000022",
        role="student",
        grades=["高二"],
        name="高二学生",
    )
    other_token, _ = _register(
        client,
        phone="13920000023",
        role="student",
        grades=["高三"],
        name="高三学生",
    )
    assignment = _create_grade_assignment(client, teacher_token)

    created = client.post(
        "/api/grade-announcements",
        headers=_headers(teacher_token),
        json={
            "title": "高二周末安排",
            "content": "周六上午进行线上答疑。",
            "target_grades": ["高二"],
        },
    )
    assert created.status_code == 201, created.text

    visible = client.get(
        "/api/grade-announcements",
        headers=_headers(student_token),
    )
    denied = client.get(
        "/api/grade-announcements",
        headers=_headers(other_token),
    )
    assert visible.status_code == 200
    assert [item["title"] for item in visible.json()] == ["高二周末安排"]
    assert denied.status_code == 200
    assert denied.json() == []

    dashboard = client.get(
        "/api/grade-dashboard",
        headers=_headers(student_token),
    )
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert body["grades"] == ["高二"]
    assert body["student_count"] == 1
    assert body["recent_announcements"][0]["title"] == "高二周末安排"
    assert [item["id"] for item in body["todo_assignments"]] == [
        assignment["id"]
    ]


def test_legacy_user_can_add_grade_and_hidden_workspace_is_not_a_class(
    client: TestClient,
) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000031",
        role="teacher",
        grades=["高一", "高二", "高三"],
        name="工作区老师",
    )
    _create_grade_assignment(client, teacher_token)

    classes = client.get("/api/classes", headers=_headers(teacher_token))
    assert classes.status_code == 200
    assert classes.json() == []

    student_token, _ = _register(
        client,
        phone="13920000032",
        role="student",
        grades=["高二"],
        name="旧账号学生",
    )
    profile = client.patch(
        "/api/auth/me",
        headers=_headers(student_token),
        json={"grades": ["高三"]},
    )
    assert profile.status_code == 200, profile.text
    assert profile.json()["grades"] == ["高三"]
    assert profile.json()["name"] == "旧账号学生"


def test_student_grade_change_switches_visible_assignments(
    client: TestClient,
) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000033",
        role="teacher",
        grades=["高二", "高三"],
        name="跨年级老师",
    )
    student_token, _ = _register(
        client,
        phone="13920000034",
        role="student",
        grades=["高二"],
        name="转年级学生",
    )
    grade_two = _create_grade_assignment(
        client,
        teacher_token,
        target_grades="高二",
        title="高二专属作业",
    )
    grade_three = _create_grade_assignment(
        client,
        teacher_token,
        target_grades="高三",
        title="高三专属作业",
    )

    before = client.get("/api/grade-assignments", headers=_headers(student_token))
    changed = client.patch(
        "/api/auth/me",
        headers=_headers(student_token),
        json={"grades": ["高三"]},
    )
    after = client.get("/api/grade-assignments", headers=_headers(student_token))

    assert changed.status_code == 200
    assert [item["id"] for item in before.json()] == [grade_two["id"]]
    assert [item["id"] for item in after.json()] == [grade_three["id"]]


def test_teacher_losing_grade_cannot_publish_new_content(
    client: TestClient,
) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000051",
        role="teacher",
        grades=["高一", "高二"],
        name="调整年级老师",
    )
    changed = client.patch(
        "/api/auth/me",
        headers=_headers(teacher_token),
        json={"grades": ["高一"]},
    )
    due_at = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    assignment = client.post(
        "/api/grade-assignments",
        headers=_headers(teacher_token),
        data={
            "title": "高二越权作业",
            "content": "不应发布",
            "target_grades": "高二",
            "due_at": due_at,
        },
    )
    paper = client.post(
        "/api/papers",
        headers=_headers(teacher_token),
        data={"title": "高二越权试卷", "subject": "数学", "grade": "高二"},
        files={"file": ("越权.pdf", b"%PDF-1.4\n%%EOF\n", "application/pdf")},
    )
    announcement = client.post(
        "/api/grade-announcements",
        headers=_headers(teacher_token),
        json={
            "title": "高二越权公告",
            "content": "不应发布",
            "target_grades": ["高二"],
        },
    )

    assert changed.status_code == 200
    assert assignment.status_code == 403
    assert paper.status_code == 403
    assert announcement.status_code == 403


def test_due_soon_count_matches_student_submission_state(
    client: TestClient,
) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000061",
        role="teacher",
        grades=["高二"],
        name="待办统计老师",
    )
    tokens = [
        _register(
            client,
            phone=f"1392000006{index}",
            role="student",
            grades=["高二"],
            name=f"待办学生{index}",
        )[0]
        for index in range(2, 6)
    ]
    assignment = _create_grade_assignment(client, teacher_token)
    assignment_id = int(assignment["id"])

    submitted = _submit(client, tokens[0], assignment_id)
    graded = _submit(client, tokens[1], assignment_id)
    returned = _submit(client, tokens[2], assignment_id)
    client.post(
        f"/api/submissions/{graded['id']}/grade",
        headers=_headers(teacher_token),
        json={"score": 95, "feedback": "完成得很好"},
    )
    client.post(
        f"/api/submissions/{returned['id']}/return",
        headers=_headers(teacher_token),
        json={"reason": "请补充解题过程"},
    )

    def due_soon(token: str) -> int:
        response = client.get("/api/grade-dashboard", headers=_headers(token))
        assert response.status_code == 200, response.text
        return int(response.json()["due_soon_count"])

    assert due_soon(tokens[0]) == 0
    assert due_soon(tokens[1]) == 0
    assert due_soon(tokens[2]) == 1
    assert due_soon(tokens[3]) == 1
    teacher_dashboard = client.get(
        "/api/grade-dashboard",
        headers=_headers(teacher_token),
    )
    assert teacher_dashboard.status_code == 200
    assert teacher_dashboard.json()["due_soon_count"] == 1


def test_teacher_can_list_students_in_managed_grades(client: TestClient) -> None:
    teacher_token, _ = _register(
        client,
        phone="13920000041",
        role="teacher",
        grades=["高一", "高二"],
        name="年级老师",
    )
    _register(
        client,
        phone="13920000042",
        role="student",
        grades=["高二"],
        name="高二学生",
    )
    _register(
        client,
        phone="13920000043",
        role="student",
        grades=["高三"],
        name="高三学生",
    )

    response = client.get(
        "/api/grade-students",
        headers=_headers(teacher_token),
    )

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["高二学生"]
