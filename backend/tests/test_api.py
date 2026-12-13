import os, uuid
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from app.main import app
def client():
    return TestClient(app)
def setup_user(c, email):
    c.post("/auth/register", json={"email": email, "password": "Passw0rd!!", "full_name": "Test User"})
    t = c.post("/auth/login", json={"email": email, "password": "Passw0rd!!"}).json()["access_token"]
    return {"Authorization": f"Bearer {t}"}
def k(): return {"Idempotency-Key": uuid.uuid4().hex}
def test_flow_and_ledger():
    with TestClient(app) as c:
        h = setup_user(c, f"{uuid.uuid4().hex[:6]}@x.com"); h2 = setup_user(c, f"{uuid.uuid4().hex[:6]}@x.com")
        a = c.post("/accounts", headers=h).json(); b = c.post("/accounts", headers=h2).json()
        assert c.post("/transactions/deposit", headers={**h, **k()}, json={"account_id": a["id"], "amount": "100.00"}).status_code == 201
        key = k(); body = {"from_account_id": a["id"], "to_account_number": b["number"], "amount": "40.00"}
        r1 = c.post("/transactions/transfer", headers={**h, **key}, json=body)
        r2 = c.post("/transactions/transfer", headers={**h, **key}, json=body)
        assert r2.json()["duplicate"] and r1.json()["transaction_id"] == r2.json()["transaction_id"]
        assert c.get("/accounts", headers=h).json()[0]["balance"] == "60.00"
        assert c.post("/transactions/withdraw", headers={**h, **k()}, json={"account_id": a["id"], "amount": "500"}).status_code == 422
def test_isolation_and_validation():
    with TestClient(app) as c:
        h = setup_user(c, f"{uuid.uuid4().hex[:6]}@x.com"); h2 = setup_user(c, f"{uuid.uuid4().hex[:6]}@x.com")
        a = c.post("/accounts", headers=h).json()
        assert c.get(f"/accounts/{a['id']}/transactions", headers=h2).status_code == 404
        assert c.post("/transactions/deposit", headers={**h, **k()}, json={"account_id": a["id"], "amount": "-5"}).status_code == 422
        assert c.get("/admin/stats", headers=h).status_code == 403
        assert c.get("/health").json()["status"] == "ok"
