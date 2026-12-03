from fastapi.testclient import TestClient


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
    assert body["user"]["name"] == "王老师"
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
        },
    )
    weak_password = client.post(
        "/api/auth/register",
        json={
            "phone": "13900000003",
            "password": "onlyletters",
            "name": "测试老师",
            "role": "teacher",
        },
    )

    assert invalid_phone.status_code == 422
    assert weak_password.status_code == 422
