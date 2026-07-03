from tests.helpers import auth_header, login_user, register_user


def test_register_and_login(client):
    reg = register_user(client, "alice", "alice@example.com")
    assert reg.status_code == 201
    token = login_user(client, "alice")
    me = client.get("/health")
    assert me.status_code == 200
    assert token


def test_login_invalid_credentials(client):
    register_user(client, "bob", "bob@example.com")
    response = client.post(
        "/auth/login",
        data={"username": "bob", "password": "wrong-password"},
    )
    assert response.status_code == 401
