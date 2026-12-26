def test_share_and_list(client, accounts, doc, grant):
    assert grant("viewer").status_code == 201
    assert grant("editor").status_code == 409
    result = client.get("/api/documents", headers=accounts["Guest"]).json["documents"]
    assert len(result) == 1
    assert result[0]["role"] == "viewer"
    collaborators = client.get(doc + "/shares", headers=accounts["Guest"]).json["shares"]
    assert collaborators[0]["user"] == {"id": 2, "name": "Guest"}


def test_viewer_cannot_edit(client, accounts, doc, grant):
    grant("viewer")
    headers = accounts["Guest"]
    assert client.get(doc, headers=headers).status_code == 200
    assert client.put(doc, headers=headers, json={"version": 1, "title": "Denied"}).status_code == 403
    assert client.delete(doc, headers=headers).status_code == 403


def test_editor_can_edit_but_cannot_share(client, accounts, doc, grant):
    grant("editor")
    headers = accounts["Guest"]
    assert client.put(doc, headers=headers, json={"version": 1, "title": "Edited"}).status_code == 200
    assert client.post(doc + "/share", headers=headers,
                       json={"email": "other@example.com", "permission": "viewer"}).status_code == 403
    assert client.delete(doc, headers=headers).status_code == 403


def test_update_and_revoke_share(client, accounts, doc, grant):
    share = grant("editor").json["share"]
    path = f"{doc}/shares/{share['id']}"
    owner, guest = accounts["Owner"], accounts["Guest"]
    assert client.put(path, headers=owner, json={"permission": "viewer"}).status_code == 200
    assert client.put(doc, headers=guest, json={"version": 1, "title": "Denied"}).status_code == 403
    assert client.delete(path, headers=guest).status_code == 403
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(doc, headers=guest).status_code == 404
    assert client.get(doc + "/shares", headers=guest).status_code == 404


def test_invalid_share(client, accounts, doc):
    route = doc + "/share"
    owner = accounts["Owner"]
    assert client.post(route, headers=owner, json={"email": "missing@example.com", "permission": "viewer"}).status_code == 404
    assert client.post(route, headers=owner, json={"email": "owner@example.com", "permission": "viewer"}).status_code == 400
    assert client.post(route, headers=owner, json={"email": "guest@example.com", "permission": "owner"}).status_code == 400
