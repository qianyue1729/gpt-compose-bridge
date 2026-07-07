import hashlib

from app.models import ApiKey
from tests.helpers import call_fx, create_customer, issue_key, setup_customer_with_key


def test_issue_key_format(client):
    resp = create_customer(client, "Acme", "acme@example.com")
    customer_id = resp.json()["id"]
    key = issue_key(client, customer_id)
    assert key["key"].startswith("mk_")
    assert len(key["key"]) == 3 + 32  # "mk_" + token_hex(16)
    assert key["prefix"] == key["key"][:10]


def test_plaintext_key_is_not_stored(client, db_session):
    _, plaintext = setup_customer_with_key(client)
    row = db_session.query(ApiKey).one()
    assert row.key_hash == hashlib.sha256(plaintext.encode()).hexdigest()
    assert plaintext not in (row.key_hash, row.prefix)


def test_missing_key_rejected(client):
    response = client.get("/v1/fx")
    assert response.status_code == 401


def test_invalid_key_rejected(client):
    response = call_fx(client, "mk_" + "0" * 32)
    assert response.status_code == 401


def test_inactive_key_rejected(client, db_session):
    _, plaintext = setup_customer_with_key(client)
    assert call_fx(client, plaintext).status_code == 200

    db_session.query(ApiKey).update({"active": False})
    db_session.commit()
    assert call_fx(client, plaintext).status_code == 401


def test_valid_key_gets_data(client):
    _, plaintext = setup_customer_with_key(client)
    response = call_fx(client, plaintext)
    assert response.status_code == 200
    body = response.json()
    assert body["base"] == "USD"
    assert "EUR" in body["rates"]
