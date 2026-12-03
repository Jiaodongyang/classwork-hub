from __future__ import annotations

import re

from fastapi.testclient import TestClient
import pytest

import app.routes.classes as class_routes


def _register(client: TestClient, payload: dict[str, str]) -> tuple[str, int]:
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    body = response.json()
    return body["access_token"], body["user"]["id"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_class(
    client: TestClient,
    token: str,
    *,
    name: str = "初二数学 A 班",
    subject: str = "数学",
    grade: str = "八年级",
) -> dict[str, object]:
    response = client.post(
        "/api/classes",
        headers=_headers(token),
        json={"name": name, "subject": subject, "grade": grade},
    )
    assert response.status_code == 201
    return response.json()


def test_teacher_can_create_class_with_unique_invite_code(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    token, teacher_id = _register(client, teacher_payload)

    first = _create_class(client, token)
    second = _create_class(client, token, name="初二数学 B 班")

    assert first["name"] == "初二数学 A 班"
    assert first["teacher_id"] == teacher_id
    assert first["teacher_name"] == teacher_payload["name"]
    assert first["member_count"] == 0
    assert re.fullmatch(r"[2-9A-HJ-NP-Z]{6}", str(first["invite_code"]))
    assert first["invite_code"] != second["invite_code"]


def test_student_cannot_create_class(
    client: TestClient,
    student_payload: dict[str, str],
) -> None:
    token, _student_id = _register(client, student_payload)

    response = client.post(
        "/api/classes",
        headers=_headers(token),
        json={"name": "违规班级", "subject": "数学", "grade": "八年级"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "仅老师可以执行此操作"


def test_student_can_join_multiple_classes_and_both_sides_see_them(
    client: TestClient,
    teacher_payload: dict[str, str],
    student_payload: dict[str, str],
) -> None:
    teacher_token, _teacher_id = _register(client, teacher_payload)
    student_token, _student_id = _register(client, student_payload)
    math_class = _create_class(client, teacher_token)
    physics_class = _create_class(
        client,
        teacher_token,
        name="初二物理晚班",
        subject="物理",
    )

    math_join = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": str(math_class["invite_code"])},
    )
    physics_join = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": f" {str(physics_class['invite_code']).lower()} "},
    )
    teacher_list = client.get(
        "/api/classes",
        headers=_headers(teacher_token),
    )
    student_list = client.get(
        "/api/classes",
        headers=_headers(student_token),
    )

    assert math_join.status_code == 201
    assert math_join.json()["member_count"] == 1
    assert math_join.json()["joined_at"] is not None
    assert physics_join.status_code == 201
    assert teacher_list.status_code == 200
    assert {item["id"] for item in teacher_list.json()} == {
        math_class["id"],
        physics_class["id"],
    }
    assert all(item["member_count"] == 1 for item in teacher_list.json())
    assert student_list.status_code == 200
    assert {item["id"] for item in student_list.json()} == {
        math_class["id"],
        physics_class["id"],
    }


def test_invite_code_is_only_visible_to_the_class_teacher(
    client: TestClient,
    teacher_payload: dict[str, str],
    student_payload: dict[str, str],
) -> None:
    teacher_token, _teacher_id = _register(client, teacher_payload)
    student_token, _student_id = _register(client, student_payload)
    classroom = _create_class(client, teacher_token)

    joined = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": classroom["invite_code"]},
    )
    teacher_detail = client.get(
        f"/api/classes/{classroom['id']}",
        headers=_headers(teacher_token),
    )
    student_detail = client.get(
        f"/api/classes/{classroom['id']}",
        headers=_headers(student_token),
    )
    student_list = client.get("/api/classes", headers=_headers(student_token))

    assert joined.status_code == 201
    assert joined.json()["invite_code"] is None
    assert teacher_detail.json()["invite_code"] == classroom["invite_code"]
    assert student_detail.json()["invite_code"] is None
    assert student_list.json()[0]["invite_code"] is None


def test_class_student_capacity_is_enforced(
    client: TestClient,
    teacher_payload: dict[str, str],
    student_payload: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(class_routes, "MAX_CLASS_STUDENTS", 1)
    teacher_token, _teacher_id = _register(client, teacher_payload)
    first_student_token, _first_student_id = _register(client, student_payload)
    second_student_token, _second_student_id = _register(
        client,
        {
            "phone": "13900000003",
            "password": "Student123",
            "name": "陈同学",
            "role": "student",
            "grades": ["高二"],
        },
    )
    classroom = _create_class(client, teacher_token)

    first_join = client.post(
        "/api/classes/join",
        headers=_headers(first_student_token),
        json={"invite_code": classroom["invite_code"]},
    )
    second_join = client.post(
        "/api/classes/join",
        headers=_headers(second_student_token),
        json={"invite_code": classroom["invite_code"]},
    )

    assert first_join.status_code == 201
    assert second_join.status_code == 409
    assert second_join.json()["detail"] == "班级人数已达 1 人上限，请联系老师"


def test_duplicate_join_and_invalid_invite_code_have_chinese_errors(
    client: TestClient,
    teacher_payload: dict[str, str],
    student_payload: dict[str, str],
) -> None:
    teacher_token, _teacher_id = _register(client, teacher_payload)
    student_token, _student_id = _register(client, student_payload)
    classroom = _create_class(client, teacher_token)

    first = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": classroom["invite_code"]},
    )
    duplicate = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": classroom["invite_code"]},
    )
    invalid = client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": "ZZZZZZ"},
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "你已经加入这个班级"
    assert invalid.status_code == 404
    assert invalid.json()["detail"] == "邀请码无效，请向老师确认"


def test_teacher_cannot_use_student_join_endpoint(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    teacher_token, _teacher_id = _register(client, teacher_payload)
    classroom = _create_class(client, teacher_token)

    response = client.post(
        "/api/classes/join",
        headers=_headers(teacher_token),
        json={"invite_code": classroom["invite_code"]},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "仅学生可以执行此操作"


def test_class_detail_rejects_non_members_and_owner_can_see_members(
    client: TestClient,
    teacher_payload: dict[str, str],
    student_payload: dict[str, str],
) -> None:
    teacher_token, _teacher_id = _register(client, teacher_payload)
    student_token, student_id = _register(client, student_payload)
    other_student_token, _other_student_id = _register(
        client,
        {
            "phone": "13900000003",
            "password": "Student123",
            "name": "陈同学",
            "role": "student",
            "grades": ["高二"],
        },
    )
    classroom = _create_class(client, teacher_token)
    client.post(
        "/api/classes/join",
        headers=_headers(student_token),
        json={"invite_code": classroom["invite_code"]},
    )

    member_detail = client.get(
        f"/api/classes/{classroom['id']}",
        headers=_headers(student_token),
    )
    non_member_detail = client.get(
        f"/api/classes/{classroom['id']}",
        headers=_headers(other_student_token),
    )
    members = client.get(
        f"/api/classes/{classroom['id']}/members",
        headers=_headers(teacher_token),
    )
    student_members = client.get(
        f"/api/classes/{classroom['id']}/members",
        headers=_headers(student_token),
    )

    assert member_detail.status_code == 200
    assert member_detail.json()["member_count"] == 1
    assert non_member_detail.status_code == 403
    assert non_member_detail.json()["detail"] == "无权查看该班级"
    assert members.status_code == 200
    assert members.json() == [
        {
            "user_id": student_id,
            "name": student_payload["name"],
            "phone": student_payload["phone"],
            "joined_at": members.json()[0]["joined_at"],
        }
    ]
    assert student_members.status_code == 403
    assert student_members.json()["detail"] == "仅老师可以执行此操作"


def test_other_teacher_cannot_view_members(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    owner_token, _owner_id = _register(client, teacher_payload)
    other_token, _other_id = _register(
        client,
        {
            "phone": "13900000004",
            "password": "Teacher123",
            "name": "赵老师",
            "role": "teacher",
            "grades": ["高一", "高二", "高三"],
        },
    )
    classroom = _create_class(client, owner_token)

    response = client.get(
        f"/api/classes/{classroom['id']}/members",
        headers=_headers(other_token),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "只有任课老师可以查看班级成员"


def test_class_endpoints_require_login(client: TestClient) -> None:
    assert client.get("/api/classes").status_code == 401
    assert client.post("/api/classes/join", json={"invite_code": "ABC234"}).status_code == 401
