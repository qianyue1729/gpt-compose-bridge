from tests.helpers import create_customer


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_customer(client):
    response = create_customer(client, "Acme", "acme@example.com", "pro")
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme"
    assert body["plan"] == "pro"


def test_duplicate_email_rejected(client):
    assert create_customer(client, "A", "dup@example.com").status_code == 201
    assert create_customer(client, "B", "dup@example.com").status_code == 409


def test_unknown_plan_rejected(client):
    response = create_customer(client, "A", "x@example.com", plan="enterprise")
    assert response.status_code == 422
