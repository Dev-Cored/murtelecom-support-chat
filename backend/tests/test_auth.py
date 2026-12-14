from fastapi.testclient import TestClient


def test_register_returns_user_without_password(client: TestClient) -> None:
    response = client.post("/auth/register", json={"username": "murzik", "password": "murmur123"})

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "murzik"
    assert "password" not in body and "password_hash" not in body


def test_register_same_username_twice(client: TestClient) -> None:
    data = {"username": "murzik", "password": "murmur123"}
    client.post("/auth/register", json=data)

    response = client.post("/auth/register", json=data)

    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post("/auth/register", json={"username": "murzik", "password": "123"})

    assert response.status_code == 422


def test_login_gives_token_that_works(client: TestClient) -> None:
    client.post("/auth/register", json={"username": "murzik", "password": "murmur123"})

    response = client.post("/auth/login", json={"username": "murzik", "password": "murmur123"})
    assert response.status_code == 200
    token = response.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "murzik"


def test_login_with_wrong_password(client: TestClient) -> None:
    client.post("/auth/register", json={"username": "murzik", "password": "murmur123"})

    response = client.post("/auth/login", json={"username": "murzik", "password": "wrong-pass"})

    assert response.status_code == 401


def test_protected_endpoint_without_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.post("/chat/session").status_code == 401
