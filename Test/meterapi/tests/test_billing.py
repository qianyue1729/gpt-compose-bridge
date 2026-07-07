from datetime import datetime

from app.plans import PLANS
from tests.helpers import call_fx, setup_customer_with_key


def _now():
    return datetime.utcnow()


def test_free_invoice_zero_under_quota(client):
    customer_id, plaintext = setup_customer_with_key(client, plan="free")
    call_fx(client, plaintext)
    now = _now()
    response = client.get(f"/customers/{customer_id}/invoice",
                          params={"year": now.year, "month": now.month})
    assert response.status_code == 200
    body = response.json()
    assert body["plan"] == "free"
    assert body["used_calls"] == 1
    assert body["overage_cents"] == 0
    assert body["total_cents"] == 0


def test_pro_invoice_base_fee_only(client):
    customer_id, plaintext = setup_customer_with_key(client, plan="pro")
    call_fx(client, plaintext)
    now = _now()
    body = client.get(f"/customers/{customer_id}/invoice",
                      params={"year": now.year, "month": now.month}).json()
    assert body["base_cents"] == 2900
    assert body["overage_calls"] == 0
    assert body["total_cents"] == 2900


def test_pro_invoice_with_overage(client, monkeypatch):
    monkeypatch.setitem(PLANS["pro"], "included_calls", 5)
    customer_id, plaintext = setup_customer_with_key(client, plan="pro")
    for _ in range(8):
        assert call_fx(client, plaintext).status_code == 200
    now = _now()
    body = client.get(f"/customers/{customer_id}/invoice",
                      params={"year": now.year, "month": now.month}).json()
    assert body["used_calls"] == 8
    assert body["overage_calls"] == 3
    assert body["overage_cents"] == 3  # 1 cent per extra call
    assert body["total_cents"] == 2903


def test_invoice_only_counts_requested_month(client):
    customer_id, plaintext = setup_customer_with_key(client, plan="free")
    call_fx(client, plaintext)
    # A month with no usage: previous month.
    now = _now()
    prev_year, prev_month = (now.year, now.month - 1) if now.month > 1 else (now.year - 1, 12)
    body = client.get(f"/customers/{customer_id}/invoice",
                      params={"year": prev_year, "month": prev_month}).json()
    assert body["used_calls"] == 0
    assert body["total_cents"] == 0


def test_invoice_unknown_customer_404(client):
    response = client.get("/customers/999/invoice", params={"year": 2026, "month": 1})
    assert response.status_code == 404
