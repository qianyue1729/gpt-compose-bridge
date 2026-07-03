from tests.helpers import auth_header, login_user, register_user, seed_admin


def test_admin_can_read_all_tasks(client, db_session):
    seed_admin(db_session)
    register_user(client, "heidi", "heidi@example.com")

    user_token = login_user(client, "heidi")
    client.post(
        "/tasks",
        json={"title": "Heidi task", "description": ""},
        headers=auth_header(user_token),
    )

    admin_token = login_user(client, "admin", password="adminpass")
    response = client.get("/admin/tasks", headers=auth_header(admin_token))

    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    tasks = response.json()
    assert len(tasks) >= 1
