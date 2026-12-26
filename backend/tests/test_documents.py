import io

import pytest

from app import create_app


def test_create_and_retrieve(client, accounts, doc):
    response = client.get(doc, headers=accounts["Owner"])
    assert response.status_code == 200
    document = response.json["document"]
    assert document["title"] == "Product Requirements"
    assert document["role"] == "owner"
    assert document["version"] == 1
    assert document["content"] == "<p></p>"


def test_update_and_reopen(client, accounts, doc):
    headers = accounts["Owner"]
    draft = {"title": "Renamed", "content": "<h1>Scope</h1><ul><li><p>Write docs</p></li></ul>"}
    result = client.put(doc, headers=headers, json={**draft, "version": 1})
    assert result.status_code == 200
    saved = client.get(doc, headers=headers).json["document"]
    assert saved["version"] == 2
    assert all(saved[field] == value for field, value in draft.items())
    assert client.put(doc, headers=headers, json={**draft, "version": 2}).json["document"]["version"] == 2


def test_stale_save_keeps_newer_changes(client, accounts, doc):
    headers = accounts["Owner"]
    assert client.put(doc, headers=headers, json={"title": "First", "version": 1}).status_code == 200
    assert client.put(doc, headers=headers, json={"title": "Stale", "version": 1}).status_code == 409
    assert client.get(doc, headers=headers).json["document"]["title"] == "First"


def test_private_and_unauthenticated_access(client, accounts, doc):
    assert client.get(doc).status_code == 401
    assert client.get(doc, headers=accounts["Other"]).status_code == 404
    assert client.delete(doc, headers=accounts["Other"]).status_code == 404
    assert client.get("/api/documents", headers=accounts["Other"]).json == {"documents": []}


def test_owner_deletes_document(client, accounts, doc, grant):
    grant("viewer")
    assert client.delete(doc, headers=accounts["Owner"]).status_code == 204
    assert client.get(doc, headers=accounts["Guest"]).status_code == 404


def test_sanitization_preserves_allowed_formatting(client, accounts, doc):
    result = client.put(doc, headers=accounts["Owner"],
                        json={"version": 1, "content": '<p class="example"><strong>Safe</strong><img alt="Illustration"></p>'})
    assert result.json["document"]["content"] == "<p><strong>Safe</strong></p>"


@pytest.mark.parametrize(("name", "content", "expected"), [
    ("notes.md", b"# Notes\n\n- Item", "<h1>Notes</h1>"),
    ("notes.txt", b"Hello <world>", "<p>Hello &lt;world&gt;</p>"),
])
def test_import(client, accounts, name, content, expected):
    result = client.post("/api/documents/import", headers=accounts["Owner"],
                         data={"file": (io.BytesIO(content), name)})
    assert result.status_code == 201
    assert result.json["document"]["title"] == "notes"
    assert expected in result.json["document"]["content"]


@pytest.mark.parametrize(("name", "content", "status"), [
    ("empty.txt", b"", 400), ("binary.txt", b"\xff", 400), ("photo.png", b"image", 415),
    ("large.md", b"x" * (2 * 1024 * 1024 + 1), 413),
], ids=["empty", "encoding", "extension", "size"])
def test_import_validation(client, accounts, name, content, status):
    result = client.post("/api/documents/import", headers=accounts["Owner"],
                         data={"file": (io.BytesIO(content), name)})
    assert result.status_code == status


def test_database_survives_reopen(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DOCSPACE_ENV", raising=False)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "data" / "docspace.sqlite"))
    monkeypatch.setenv("JWT_SECRET_KEY", "local-test-secret-for-two-app-instances")
    config = {"TESTING": True, "RATELIMIT_ENABLED": False}
    first = create_app(config).test_client()
    session = first.post("/api/auth/register", json={
        "name": "Writer", "email": "writer@example.com", "password": "Example123!",
    }).json
    headers = {"Authorization": f"Bearer {session['token']}"}
    created = first.post("/api/documents", headers=headers, json={"title": "Persistent"}).json["document"]
    second = create_app(config).test_client()
    assert second.get(f"/api/documents/{created['id']}", headers=headers).json["document"]["title"] == "Persistent"
