import pytest

from app import create_app


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://",
                       "RATELIMIT_ENABLED": False})


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, name):
    return client.post("/api/auth/register", json={
        "name": name, "email": f"{name.lower()}@example.com", "password": "Example123!",
    })


@pytest.fixture
def accounts(client):
    return {
        name: {"Authorization": f"Bearer {register(client, name).json['token']}"}
        for name in ("Owner", "Guest", "Other")
    }


@pytest.fixture
def doc(client, accounts):
    result = client.post("/api/documents", headers=accounts["Owner"], json={"title": "Product Requirements"})
    return f"/api/documents/{result.json['document']['id']}"


@pytest.fixture
def grant(client, accounts, doc):
    def share(permission):
        return client.post(doc + "/share", headers=accounts["Owner"],
                           json={"email": "guest@example.com", "permission": permission})
    return share
