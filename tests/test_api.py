import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
import rates
from db import Base, get_db
from main import app
from security import hash_password

FAKE_RATES = {"RUB": 1.0, "USD": 90.0, "EUR": 100.0, "CNY": 12.0}


@pytest.fixture()
def session_factory():
    """Отдельная БД в памяти для каждого теста."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def client(session_factory, monkeypatch):
    def override():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[get_db] = override
    # подменяем сторонний API, чтобы тесты не зависели от интернета
    monkeypatch.setattr(rates, "get_rates", lambda: FAKE_RATES)
    monkeypatch.setattr("main.get_rates", lambda: FAKE_RATES)
    yield TestClient(app)
    app.dependency_overrides.clear()


def auth(client, email="user@t.ru", password="secret123"):
    client.post("/api/auth/register", json={"email": email, "name": "Тест", "password": password})
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def make_admin(session_factory):
    db = session_factory()
    db.add(models.User(email="admin@t.ru", name="Admin", role="admin",
                       password_hash=hash_password("admin123")))
    db.commit()
    db.close()


def new_client(client, headers, name="ООО Тест"):
    return client.post("/api/clients", json={"name": name}, headers=headers).json()["id"]


def new_order(client, headers, cid, **kw):
    data = {"title": "Заказ", "amount": 100, "currency": "USD", "client_id": cid}
    data.update(kw)
    return client.post("/api/orders", json=data, headers=headers)


# ---------- регистрация и вход ----------
def test_register_ok(client):
    r = client.post("/api/auth/register",
                    json={"email": "a@t.ru", "name": "Анна", "password": "secret123"})
    assert r.status_code == 201
    assert "password" not in r.json() and "password_hash" not in r.json()


def test_register_duplicate_email(client):
    auth(client)
    r = client.post("/api/auth/register",
                    json={"email": "user@t.ru", "name": "Тест", "password": "secret123"})
    assert r.status_code == 409


def test_register_short_password(client):
    r = client.post("/api/auth/register",
                    json={"email": "b@t.ru", "name": "Боб", "password": "123"})
    assert r.status_code == 422


def test_login_wrong_password(client):
    auth(client)
    r = client.post("/api/auth/login", json={"email": "user@t.ru", "password": "wrong"})
    assert r.status_code == 401


def test_orders_require_auth(client):
    assert client.get("/api/orders").status_code == 401


# ---------- CRUD заказов ----------
def test_order_crud(client):
    h = auth(client)
    cid = new_client(client, h)
    r = new_order(client, h, cid)
    assert r.status_code == 201
    oid = r.json()["id"]
    assert r.json()["amount_rub"] == 9000.0          # 100 USD * 90

    r = client.get(f"/api/orders/{oid}", headers=h)
    assert r.status_code == 200

    data = {"title": "Новое", "amount": 10, "currency": "EUR", "client_id": cid, "status": "done"}
    r = client.put(f"/api/orders/{oid}", json=data, headers=h)
    assert r.json()["amount_rub"] == 1000.0          # 10 EUR * 100
    assert r.json()["status"] == "done"

    assert client.delete(f"/api/orders/{oid}", headers=h).status_code == 204
    assert client.get(f"/api/orders/{oid}", headers=h).status_code == 404


def test_order_validation(client):
    h = auth(client)
    cid = new_client(client, h)
    assert new_order(client, h, cid, amount=-5).status_code == 422
    assert new_order(client, h, cid, currency="XXX").status_code == 422
    assert new_order(client, h, 9999).status_code == 422   # несуществующий клиент


# ---------- роли и права ----------
def test_user_cannot_access_foreign_order(client):
    h1 = auth(client, "u1@t.ru")
    h2 = auth(client, "u2@t.ru")
    cid = new_client(client, h1)
    oid = new_order(client, h1, cid).json()["id"]
    assert client.get(f"/api/orders/{oid}", headers=h2).status_code == 403
    assert client.delete(f"/api/orders/{oid}", headers=h2).status_code == 403
    assert client.get("/api/orders", headers=h2).json()["total"] == 0


def test_admin_sees_and_deletes_any_order(client, session_factory):
    h1 = auth(client, "u1@t.ru")
    cid = new_client(client, h1)
    oid = new_order(client, h1, cid).json()["id"]
    make_admin(session_factory)
    r = client.post("/api/auth/login", json={"email": "admin@t.ru", "password": "admin123"})
    ha = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert client.get("/api/orders", headers=ha).json()["total"] == 1
    assert client.delete(f"/api/orders/{oid}", headers=ha).status_code == 204


def test_manager_cannot_use_admin_api(client):
    h = auth(client)
    assert client.get("/api/admin/users", headers=h).status_code == 403


def test_blocked_user_cannot_login(client, session_factory):
    auth(client, "bad@t.ru")
    make_admin(session_factory)
    r = client.post("/api/auth/login", json={"email": "admin@t.ru", "password": "admin123"})
    ha = {"Authorization": "Bearer " + r.json()["access_token"]}
    uid = [u for u in client.get("/api/admin/users", headers=ha).json()
           if u["email"] == "bad@t.ru"][0]["id"]
    assert client.patch(f"/api/admin/users/{uid}", json={"is_active": False},
                        headers=ha).status_code == 200
    r = client.post("/api/auth/login", json={"email": "bad@t.ru", "password": "secret123"})
    assert r.status_code == 403


# ---------- поиск, пагинация, безопасность ----------
def test_pagination_and_search(client):
    h = auth(client)
    cid = new_client(client, h)
    for i in range(12):
        new_order(client, h, cid, title=f"Заказ {i}")
    page1 = client.get("/api/orders?page=1&per_page=10", headers=h).json()
    page2 = client.get("/api/orders?page=2&per_page=10", headers=h).json()
    assert page1["total"] == 12 and page1["pages"] == 2
    assert len(page1["items"]) == 10 and len(page2["items"]) == 2
    found = client.get("/api/orders?search=Заказ 11", headers=h).json()
    assert found["total"] == 1


def test_sql_injection_in_search(client):
    h = auth(client)
    cid = new_client(client, h)
    new_order(client, h, cid)
    r = client.get("/api/orders", params={"search": "' OR '1'='1"}, headers=h)
    assert r.status_code == 200
    assert r.json()["total"] == 0    # инъекция не сработала


def test_rates_endpoint(client):
    r = client.get("/api/rates")
    assert r.status_code == 200 and r.json()["USD"] == 90.0