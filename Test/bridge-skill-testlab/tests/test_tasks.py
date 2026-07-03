from tests.helpers import auth_header, login_user, register_user


def test_user_can_create_and_list_own_tasks(client):
    register_user(client, "carol", "carol@example.com")
    token = login_user(client, "carol")

    create_resp = client.post(
        "/tasks",
        json={"title": "My task", "description": "Do something"},
        headers=auth_header(token),
    )
    assert create_resp.status_code == 201

    list_resp = client.get("/tasks", headers=auth_header(token))
    assert list_resp.status_code == 200
    tasks = list_resp.json()
    assert len(tasks) >= 1
    assert all(task["owner_id"] == create_resp.json()["owner_id"] for task in tasks)


def test_user_cannot_read_other_users_tasks(client):
    register_user(client, "dave", "dave@example.com")
    register_user(client, "erin", "erin@example.com")

    dave_token = login_user(client, "dave")
    erin_token = login_user(client, "erin")

    dave_task = client.post(
        "/tasks",
        json={"title": "Dave private task", "description": ""},
        headers=auth_header(dave_token),
    ).json()

    response = client.get(
        f"/tasks/{dave_task['id']}",
        headers=auth_header(erin_token),
    )

    assert response.status_code == 403, f"Expected 403, got {response.status_code}"
