import pytest

from app.db import get_db
from app.main import app
from tests.conftest import make_transfer


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_health_fails_when_db_down(client):
    class BrokenSession:
        def execute(self, *_):
            raise RuntimeError("db down")

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    assert client.get("/health").status_code == 503


def test_create_transfer_calculates_fee_and_total(client):
    r = make_transfer(client, amount=100)
    assert r.status_code == 201
    body = r.json()
    assert (body["amount"], body["fee"], body["total"], body["status"]) == ("100.00", "3.00", "103.00", "PENDING")


def test_minimum_fee_applied(client):
    body = make_transfer(client, amount=50).json()
    assert (body["fee"], body["total"]) == ("2.00", "52.00")


@pytest.mark.parametrize("amount", [9.99, 1000.01, 0, -50, "abc", 10.005])
def test_invalid_amount_returns_400(client, amount):
    r = make_transfer(client, amount=amount)
    assert r.status_code == 400
    assert "amount" in r.json()["error"]


def test_boundaries_accepted(client):
    assert make_transfer(client, amount=10).status_code == 201
    assert make_transfer(client, amount=1000).status_code == 201


def test_missing_field_returns_400(client):
    r = client.post("/transfers", json={"customerId": 1, "amount": 50})
    assert r.status_code == 400 and "recipientId" in r.json()["error"]


def test_unknown_customer_400(client):
    assert make_transfer(client, customer=99).status_code == 400


def test_recipient_of_another_customer_400(client):
    r = make_transfer(client, customer=1, recipient=2)
    assert r.status_code == 400 and "recipient" in r.json()["error"]


def test_get_transfer_and_404(client):
    tid = make_transfer(client).json()["id"]
    assert client.get(f"/transfers/{tid}").json()["id"] == tid
    assert client.get("/transfers/9999").status_code == 404


def test_cancel_pending_then_409(client):
    tid = make_transfer(client).json()["id"]
    r = client.patch(f"/transfers/{tid}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    assert client.patch(f"/transfers/{tid}/cancel").status_code == 409


def test_cancel_unknown_404(client):
    assert client.patch("/transfers/9999/cancel").status_code == 404


def test_list_newest_first_and_status_filter(client):
    a = make_transfer(client, amount=20).json()["id"]
    b = make_transfer(client, amount=30).json()["id"]
    client.patch(f"/transfers/{a}/cancel")
    ids = [t["id"] for t in client.get("/customers/1/transfers").json()]
    assert ids == [b, a]
    cancelled = client.get("/customers/1/transfers?status=CANCELLED").json()
    assert [t["id"] for t in cancelled] == [a]
    assert client.get("/customers/1/transfers?status=BOGUS").status_code == 400
    assert client.get("/customers/99/transfers").status_code == 404
    assert client.get("/customers/2/transfers").json() == []


# ---- idempotency ----
def post_with_key(client, key, **kw):
    body = {"customerId": kw.get("customer", 1), "recipientId": kw.get("recipient", 1), "amount": kw.get("amount", 100)}
    return client.post("/transfers", json=body, headers={"Idempotency-Key": key})


def test_same_key_same_request_creates_one_transfer(client):
    first = post_with_key(client, "abc-1")
    second = post_with_key(client, "abc-1")
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.headers["Idempotent-Replayed"] == "true"
    assert second.json()["id"] == first.json()["id"]
    assert len(client.get("/customers/1/transfers").json()) == 1


def test_same_key_different_request_409(client):
    post_with_key(client, "abc-2", amount=100)
    r = post_with_key(client, "abc-2", amount=200)
    assert r.status_code == 409
    assert len(client.get("/customers/1/transfers").json()) == 1


def test_no_key_creates_separate_transfers(client):
    make = lambda: client.post("/transfers", json={"customerId": 1, "recipientId": 1, "amount": 100})
    assert make().json()["id"] != make().json()["id"]


def test_key_is_scoped_per_customer(client):
    assert post_with_key(client, "shared", customer=1, recipient=1).status_code == 201
    assert post_with_key(client, "shared", customer=2, recipient=2).status_code == 201


def test_invalid_request_with_key_does_not_burn_the_key(client):
    assert post_with_key(client, "abc-3", amount=5).status_code == 400
    assert post_with_key(client, "abc-3", amount=50).status_code == 201


def test_bad_key_header_400(client):
    assert post_with_key(client, " ").status_code == 400
    assert post_with_key(client, "x" * 101).status_code == 400


def test_docs_page_available(client):
    assert client.get("/docs").status_code == 200
