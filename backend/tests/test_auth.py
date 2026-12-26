from .conftest import register


def test_registration(client):
    response = register(client, "Writer")
    assert response.status_code == 201
    assert response.json["user"] == {"id": 1, "name": "Writer", "email": "writer@example.com"}
    assert register(client, "Writer").status_code == 409


def test_validation(client):
    assert client.post("/api/auth/register", json=[]).status_code == 400
    assert client.post("/api/auth/register", json={"email": "not an email"}).status_code == 400


def test_login(client, accounts):
    login = {"email": "OWNER@example.com", "password": "Example123!"}
    session = client.post("/api/auth/login", json=login)
    assert session.status_code == 200
    assert session.json["user"]["name"] == "Owner"
    login["password"] = "incorrect"
    assert client.post("/api/auth/login", json=login).status_code == 401


def test_logout_revokes_session(client, accounts):
    headers = accounts["Owner"]
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_login_rate_limit():
    from app import create_app

    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    client = app.test_client()
    for _ in range(15):
        assert client.post("/api/auth/login", json={}).status_code == 400
    assert client.post("/api/auth/login", json={}).status_code == 429
