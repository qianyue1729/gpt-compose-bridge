from fastapi.testclient import TestClient


def create_customer(client: TestClient, name: str, email: str, plan: str = "free"):
    return client.post("/customers", json={"name": name, "email": email, "plan": plan})


def issue_key(client: TestClient, customer_id: int) -> dict:
    response = client.post(f"/customers/{customer_id}/keys")
    assert response.status_code == 201, response.text
    return response.json()


def setup_customer_with_key(client: TestClient, plan: str = "free",
                            email: str = "c@example.com") -> tuple[int, str]:
    """Returns (customer_id, plaintext_api_key)."""
    resp = create_customer(client, "Test Co", email, plan)
    assert resp.status_code == 201, resp.text
    customer_id = resp.json()["id"]
    key = issue_key(client, customer_id)
    return customer_id, key["key"]


def call_fx(client: TestClient, api_key: str):
    return client.get("/v1/fx", headers={"X-API-Key": api_key})
