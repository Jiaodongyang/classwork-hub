from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import User
from .security import hash_password


DEMO_USERS = (
    {
        "phone": "13800138000",
        "password": "Demo1234",
        "name": "张老师",
        "role": "teacher",
        "grades": ["高一", "高二", "高三"],
    },
    {
        "phone": "13800138001",
        "password": "Demo1234",
        "name": "小明",
        "role": "student",
        "grades": ["高一"],
    },
)


def seed_demo_users(db: Session) -> None:
    for demo in DEMO_USERS:
        existing = db.scalar(select(User).where(User.phone == demo["phone"]))
        if existing is not None:
            if not existing.grades:
                existing.grades = demo["grades"]
            continue
        db.add(
            User(
                phone=demo["phone"],
                password_hash=hash_password(demo["password"]),
                name=demo["name"],
                role=demo["role"],
                grades=demo["grades"],
            )
        )
    db.commit()
