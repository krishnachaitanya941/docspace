def test_editor_restores_snapshot_without_losing_history(client, accounts, doc, grant):
    owner, guest = accounts["Owner"], accounts["Guest"]
    new_content = "<h1>Plan</h1>"
    updated = client.put(doc, headers=owner, json={"version": 1, "content": new_content})
    assert updated.json["document"]["version"] == 2
    grant("viewer")
    restore = doc + "/versions/1/restore"
    assert client.get(doc + "/versions/1", headers=guest).json["content"] == "<p></p>"
    assert client.post(restore, headers=guest, json={"version": 2}).status_code == 403
    share = client.get(doc + "/shares", headers=owner).json["shares"][0]
    client.put(f"{doc}/shares/{share['id']}", headers=owner, json={"permission": "editor"})
    assert client.post(restore, headers=guest, json={"version": 1}).status_code == 409
    restored = client.post(restore, headers=guest, json={"version": 2}).json["document"]
    assert (restored["version"], restored["content"]) == (3, "<p></p>")
    assert client.post(restore, headers=guest, json={"version": 3}).json["document"]["version"] == 3
    assert client.get(doc + "/versions/2", headers=guest).json["content"] == new_content
    assert [item["version"] for item in client.get(doc + "/versions", headers=owner).json["versions"]] == [3, 2, 1]


def test_activity_visibility(client, accounts, doc, grant):
    owner, guest, other = (accounts[name] for name in ("Owner", "Guest", "Other"))
    first = grant("viewer").json["share"]
    second = client.post(doc + "/share", headers=owner,
                         json={"email": "other@example.com", "permission": "editor"}).json["share"]
    client.put(f"{doc}/shares/{first['id']}", headers=owner, json={"permission": "editor"})
    client.delete(f"{doc}/shares/{second['id']}", headers=owner)
    path = doc + "/activity"
    owner_events = client.get(path, headers=owner).json["activity"]
    assert [item["event"] for item in owner_events] == ["revoked", "permission_changed", "shared", "shared", "created"]
    guest_events = client.get(path, headers=guest).json["activity"]
    assert [item["event"] for item in guest_events] == ["permission_changed", "shared", "created"]
    assert guest_events[0]["actor"]["name"] == "Owner"
    assert client.get(path, headers=other).status_code == 404


def test_exports_preserve_structure_and_permissions(client, accounts, doc, grant):
    owner, guest = accounts["Owner"], accounts["Guest"]
    assert client.get(doc + "/export/html", headers=guest).status_code == 404
    grant("viewer")
    client.put(doc, headers=owner, json={"title": "Plans <2026>", "version": 1,
                                       "content": "<h2>Tasks</h2><p>Start here.</p><ul><li>Write docs</li></ul>"})
    markdown = client.get(doc + "/export/md", headers=guest).json["content"]
    assert all(fragment in markdown for fragment in ("## Tasks", "Start here.", "- Write docs"))
    html = client.get(doc + "/export/html", headers=guest).json["content"]
    assert "<title>Plans &lt;2026&gt;</title>" in html
    assert "<li>Write docs</li>" in html


def test_retry_after_lost_response_is_idempotent(client, accounts, doc):
    headers = accounts["Owner"]
    draft = {"version": 1, "title": "Saved once"}
    assert client.put(doc, headers=headers, json=draft).json["document"]["version"] == 2
    assert client.put(doc, headers=headers, json=draft).json["document"]["version"] == 2
    assert len(client.get(doc + "/versions", headers=headers).json["versions"]) == 2


def test_deleted_document_id_is_never_reused(client, accounts, doc):
    owner = accounts["Owner"]
    assert client.delete(doc, headers=owner).status_code == 204
    created = client.post("/api/documents", headers=owner, json={}).json["document"]
    assert doc.rsplit("/", 1)[-1] != str(created["id"])
    assert client.get(doc, headers=owner).status_code == 404
