from app.models import UsageRecord
from app.plans import PLANS
from tests.helpers import call_fx, issue_key, setup_customer_with_key


def test_each_call_is_metered(client, db_session):
    _, plaintext = setup_customer_with_key(client)
    call_fx(client, plaintext)
    call_fx(client, plaintext)
    assert db_session.query(UsageRecord).count() == 2


def test_free_plan_hard_limit(client, monkeypatch):
    monkeypatch.setitem(PLANS["free"], "included_calls", 3)
    _, plaintext = setup_customer_with_key(client, plan="free")
    for _ in range(3):
        assert call_fx(client, plaintext).status_code == 200
    assert call_fx(client, plaintext).status_code == 429


def test_quota_is_per_customer_not_per_key(client, monkeypatch, db_session):
    monkeypatch.setitem(PLANS["free"], "included_calls", 2)
    customer_id, key1 = setup_customer_with_key(client, plan="free")
    key2 = issue_key(client, customer_id)["key"]

    assert call_fx(client, key1).status_code == 200
    assert call_fx(client, key2).status_code == 200
    # Third call exceeds the shared customer quota regardless of key used.
    assert call_fx(client, key2).status_code == 429


def test_pro_plan_never_blocked(client, monkeypatch):
    monkeypatch.setitem(PLANS["pro"], "included_calls", 2)
    _, plaintext = setup_customer_with_key(client, plan="pro")
    for _ in range(5):
        assert call_fx(client, plaintext).status_code == 200
