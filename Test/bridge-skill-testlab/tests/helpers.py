from app.models import User
from app.schemas import UserCreate
from app.services.user_service import create_user
from fastapi.testclient import TestClient


def register_user(client: TestClient, username: str, email: str, password: str = "secret123"):
    return client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": password},
    )


def login_user(client: TestClient, username: str, password: str = "secret123") -> str:
    response = client.post(
        "/auth/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def seed_admin(db_session, username: str = "admin", email: str = "admin@example.com") -> User:
    return create_user(
        db_session,
        UserCreate(username=username, email=email, password="adminpass"),
        is_admin=True,
    )
