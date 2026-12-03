from collections.abc import Callable
from datetime import datetime
import time

import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_JWT_SECRET, Settings, validate_runtime_settings


def test_register_returns_token_and_teacher_identity(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    response = client.post("/api/auth/register", json=teacher_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "teacher"
    assert body["user"]["grades"] == ["高一", "高二", "高三"]
    assert body["user"]["name"] == "王老师"
    created_at = datetime.fromisoformat(
        body["user"]["created_at"].replace("Z", "+00:00")
    )
    updated_at = datetime.fromisoformat(
        body["user"]["updated_at"].replace("Z", "+00:00")
    )
    assert updated_at >= created_at
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


def test_register_student_and_restore_identity_from_token(
    client: TestClient,
    student_payload: dict[str, str],
) -> None:
    register_response = client.post("/api/auth/register", json=student_payload)
    token = register_response.json()["access_token"]

    me_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert me_response.status_code == 200
    assert me_response.json()["phone"] == student_payload["phone"]
    assert me_response.json()["role"] == "student"
    assert me_response.json()["grades"] == ["高二"]


def test_duplicate_phone_is_rejected(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    first = client.post("/api/auth/register", json=teacher_payload)
    second = client.post("/api/auth/register", json=teacher_payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "该手机号已注册，请直接登录"


def test_login_with_correct_and_wrong_password(
    client: TestClient,
    teacher_payload: dict[str, str],
) -> None:
    client.post("/api/auth/register", json=teacher_payload)

    success = client.post(
        "/api/auth/login",
        json={
            "phone": teacher_payload["phone"],
            "password": teacher_payload["password"],
        },
    )
    failure = client.post(
        "/api/auth/login",
        json={"phone": teacher_payload["phone"], "password": "WrongPass1"},
    )

    assert success.status_code == 200
    assert success.json()["user"]["role"] == "teacher"
    assert failure.status_code == 401
    assert failure.json()["detail"] == "手机号或密码错误"


def test_unauthenticated_profile_request_is_rejected(client: TestClient) -> None:
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "请先登录"


def test_invalid_phone_and_weak_password_are_rejected(client: TestClient) -> None:
    invalid_phone = client.post(
        "/api/auth/register",
        json={
            "phone": "12345",
            "password": "Teacher123",
            "name": "测试老师",
            "role": "teacher",
            "grades": ["高一"],
        },
    )
    weak_password = client.post(
        "/api/auth/register",
        json={
            "phone": "13900000003",
            "password": "onlyletters",
            "name": "测试老师",
            "role": "teacher",
            "grades": ["高一"],
        },
    )

    assert invalid_phone.status_code == 422
    assert weak_password.status_code == 422


def test_student_requires_exactly_one_grade(client: TestClient) -> None:
    base = {
        "phone": "13900000101",
        "password": "Student123",
        "name": "年级测试学生",
        "role": "student",
    }

    missing = client.post("/api/auth/register", json=base)
    too_many = client.post(
        "/api/auth/register",
        json={**base, "grades": ["高一", "高二"]},
    )
    valid = client.post(
        "/api/auth/register",
        json={**base, "grades": ["高三"]},
    )

    assert missing.status_code == 422
    assert too_many.status_code == 422
    assert valid.status_code == 201
    assert valid.json()["user"]["grades"] == ["高三"]


def test_teacher_can_manage_all_three_grades(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "phone": "13900000102",
            "password": "Teacher123",
            "name": "三班老师",
            "role": "teacher",
            "grades": ["高一", "高二", "高三"],
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["grades"] == ["高一", "高二", "高三"]


def test_profile_name_cannot_be_blank(
    client: TestClient,
    student_payload: dict[str, str],
) -> None:
    register = client.post("/api/auth/register", json=student_payload)
    token = register.json()["access_token"]

    response = client.patch(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "   "},
    )

    assert response.status_code == 422


def test_profile_cannot_change_identity_or_phone(
    client: TestClient,
    student_payload: dict[str, str],
) -> None:
    register = client.post("/api/auth/register", json=student_payload)
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    role_change = client.patch(
        "/api/auth/me",
        headers=headers,
        json={"role": "teacher"},
    )
    phone_change = client.patch(
        "/api/auth/me",
        headers=headers,
        json={"phone": "13900000999"},
    )
    current = client.get("/api/auth/me", headers=headers)

    assert role_change.status_code == 422
    assert phone_change.status_code == 422
    assert current.status_code == 200
    assert current.json()["role"] == "student"
    assert current.json()["phone"] == student_payload["phone"]


def test_registration_profile_persists_across_login_and_update(
    client: TestClient,
    student_payload: dict[str, str],
) -> None:
    register = client.post("/api/auth/register", json=student_payload)

    assert register.status_code == 201
    token = register.json()["access_token"]
    initial_profile = register.json()["user"]
    assert initial_profile["phone"] == student_payload["phone"]
    assert initial_profile["name"] == student_payload["name"]
    assert initial_profile["role"] == "student"
    assert initial_profile["created_at"]
    assert initial_profile["updated_at"]

    time.sleep(0.01)
    updated = client.patch(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "李同学改"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "李同学改"

    login = client.post(
        "/api/auth/login",
        json={
            "phone": student_payload["phone"],
            "password": student_payload["password"],
        },
    )
    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )

    assert login.status_code == 200
    assert login.json()["user"]["name"] == "李同学改"
    assert me.status_code == 200
    assert me.json()["name"] == "李同学改"
    assert me.json()["phone"] == student_payload["phone"]
    assert me.json()["role"] == "student"
    assert me.json()["grades"] == ["高二"]
    assert me.json()["created_at"] == initial_profile["created_at"]
    assert me.json()["updated_at"] > initial_profile["updated_at"]


def test_registration_profile_survives_service_restart(
    client_factory: Callable[[], TestClient],
    student_payload: dict[str, str],
) -> None:
    with client_factory() as first_client:
        register = first_client.post("/api/auth/register", json=student_payload)
        assert register.status_code == 201
        token = register.json()["access_token"]
        registered_profile = register.json()["user"]

        updated = first_client.patch(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
            json={"name": "李同学重启后", "grades": ["高三"]},
        )
        assert updated.status_code == 200
        updated_profile = updated.json()
        assert updated_profile["name"] == "李同学重启后"
        assert updated_profile["grades"] == ["高三"]

    with client_factory() as restarted_client:
        login = restarted_client.post(
            "/api/auth/login",
            json={
                "phone": student_payload["phone"],
                "password": student_payload["password"],
            },
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        restored = restarted_client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert restored.status_code == 200
    profile = restored.json()
    assert profile["name"] == "李同学重启后"
    assert profile["phone"] == student_payload["phone"]
    assert profile["role"] == "student"
    assert profile["grades"] == ["高三"]
    assert profile["created_at"] == registered_profile["created_at"]
    assert profile["updated_at"] == updated_profile["updated_at"]


def test_production_rejects_default_secret_and_demo_seed() -> None:
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        validate_runtime_settings(
            Settings(
                environment="production",
                jwt_secret=DEFAULT_JWT_SECRET,
                seed_demo=False,
            )
        )

    with pytest.raises(RuntimeError, match="SEED_DEMO"):
        validate_runtime_settings(
            Settings(
                environment="production",
                jwt_secret="a" * 32,
                seed_demo=True,
            )
        )
