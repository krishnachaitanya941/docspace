from flask import Blueprint, abort, request
from flask_jwt_extended import jwt_required
from sqlalchemy import exists, or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import load_only

from .auth import current_user, email_from, find_user, json_object
from .file_import import read_upload
from .models import Document, DocumentActivity, DocumentShare, DocumentVersion, db, now, timestamp
from .rich_text import sanitize

documents = Blueprint("documents", __name__, url_prefix="/api/documents")


def document_access(document_id, user_id, allowed=("owner", "editor", "viewer")):
    document = db.session.get(Document, document_id)
    if document is None:
        abort(404, "This document was deleted or you no longer have access.")
    role = "owner" if document.owner_id == user_id else db.session.scalar(
        db.select(DocumentShare.permission).where(
            DocumentShare.document_id == document_id, DocumentShare.shared_with_user_id == user_id,
        )
    )
    if role is None:
        abort(404, "This document was deleted or you no longer have access.")
    if role not in allowed:
        abort(403, "Your permission level does not allow this action.")
    return document, role


def document_data(document, role, *, content=False, shared=False):
    result = {
        "id": document.id, "title": document.title, "owner": document.owner.public(),
        "role": role, "version": document.version, "shared": shared or role != "owner",
        "createdAt": timestamp(document.created_at), "updatedAt": timestamp(document.updated_at),
    }
    if content:
        result["content"] = document.content
    return result


def validated_title(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 120 or "\x00" in value:
        abort(400, "Enter a title between 1 and 120 characters.")
    return value.strip()


def log_activity(document_id, actor_id, event, *, recipient_id=None, permission=None):
    db.session.add(DocumentActivity(document_id=document_id, actor_id=actor_id, event=event,
                                    recipient_id=recipient_id, permission=permission))


def insert_document(user, title, content):
    document = Document(owner=user, title=title, content=content)
    db.session.add(document)
    db.session.flush()
    db.session.add(DocumentVersion(document_id=document.id, version=document.version, title=title,
                                   content=content, created_at=document.updated_at))
    log_activity(document.id, user.id, "created")
    return document


def create_document(user, title, content):
    document = insert_document(user, title, content)
    db.session.commit()
    return {"document": document_data(document, "owner", content=True)}, 201


@documents.get("")
@jwt_required()
def collection():
    user = current_user()
    shares = db.select(DocumentShare.permission).where(
        DocumentShare.document_id == Document.id, DocumentShare.shared_with_user_id == user.id,
    ).scalar_subquery()
    shared = exists().where(DocumentShare.document_id == Document.id)
    rows = db.session.execute(db.select(Document, shares, shared).options(load_only(
        Document.id, Document.title, Document.owner_id, Document.version,
        Document.created_at, Document.updated_at,
    )).where(
        or_(Document.owner_id == user.id, shares.is_not(None)),
    ).order_by(Document.updated_at.desc(), Document.id.desc()))
    return {"documents": [document_data(doc, role or "owner", shared=flag) for doc, role, flag in rows]}


@documents.post("")
@jwt_required()
def create():
    data = json_object()
    return create_document(current_user(), validated_title(data.get("title", "Untitled document")),
                           sanitize(data.get("content", "<p></p>")))


@documents.get("/<int:document_id>")
@jwt_required()
def get(document_id):
    document, role = document_access(document_id, current_user().id)
    return {"document": document_data(document, role, content=True)}


@documents.post("/import")
@jwt_required()
def import_document():
    user = current_user()
    title, content = read_upload()
    return create_document(user, validated_title(title), content)


def save_document(document, role, user_id, version, title, content, *, event="updated"):
    if type(version) is not int or version < 1:
        abort(400, "Supply the version you edited.")
    same_draft = (title, content) == (document.title, document.content)
    if event == "updated" and same_draft and document.version in (version, version + 1):
        return {"document": document_data(document, role, content=True)}
    if version != document.version:
        abort(409, "A newer version is available. Keep a copy of your draft before reloading.")
    if same_draft:
        return {"document": document_data(document, role, content=True)}

    document_id = document.id
    previous = DocumentVersion(document_id=document_id, version=version, title=document.title,
                               content=document.content, created_at=document.updated_at)
    saved_at = now()
    condition = or_(Document.owner_id == user_id, exists().where(
        DocumentShare.document_id == Document.id, DocumentShare.shared_with_user_id == user_id,
        DocumentShare.permission == "editor",
    ))
    result = db.session.execute(update(Document).where(
        Document.id == document.id, Document.version == version, condition,
    ).values(title=title, content=content, version=version + 1, updated_at=saved_at))
    if result.rowcount != 1:
        db.session.rollback()
        document_access(document_id, user_id, ("owner", "editor"))
        abort(409, "A newer version is available. Keep a copy of your draft before reloading.")
    if db.session.get(DocumentVersion, (document_id, version)) is None:
        db.session.add(previous)
    db.session.add(DocumentVersion(document_id=document_id, version=version + 1, title=title,
                                   content=content, created_at=saved_at))
    log_activity(document_id, user_id, event)
    db.session.commit()
    return {"document": document_data(document, role, content=True)}


@documents.put("/<int:document_id>")
@jwt_required()
def put(document_id):
    user = current_user()
    document, role = document_access(document_id, user.id, ("owner", "editor"))
    data = json_object()
    return save_document(document, role, user.id, data.get("version"),
                         validated_title(data.get("title", document.title)),
                         sanitize(data["content"]) if "content" in data else document.content)


@documents.delete("/<int:document_id>")
@jwt_required()
def remove(document_id):
    document, _ = document_access(document_id, current_user().id, ("owner",))
    db.session.delete(document)
    db.session.commit()
    return "", 204


def share_data(share, include_email):
    result = {"id": share.id, "user": share.user.public(), "permission": share.permission}
    if include_email:
        result["user"]["email"] = share.user.email
    return result


def permission_from(data):
    permission = data.get("permission")
    if permission not in ("viewer", "editor"):
        abort(400, "Choose Viewer or Editor.")
    return permission


@documents.get("/<int:document_id>/shares")
@jwt_required()
def shares(document_id):
    _, role = document_access(document_id, current_user().id)
    rows = db.session.scalars(db.select(DocumentShare).where(
        DocumentShare.document_id == document_id,
    ).order_by(DocumentShare.id))
    return {"shares": [share_data(share, role == "owner") for share in rows]}


@documents.post("/<int:document_id>/share")
@jwt_required()
def share(document_id):
    document, _ = document_access(document_id, current_user().id, ("owner",))
    data = json_object()
    permission = permission_from(data)
    recipient = find_user(email_from(data))
    if recipient is None:
        abort(404, "No registered user has that email address.")
    if recipient.id == document.owner_id:
        abort(400, "The owner already has full access.")
    entry = DocumentShare(document_id=document.id, user=recipient, permission=permission)
    db.session.add(entry)
    log_activity(document.id, document.owner_id, "shared", recipient_id=recipient.id, permission=permission)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "This user already has access.")
    return {"share": share_data(entry, True)}, 201


@documents.route("/<int:document_id>/shares/<int:share_id>", methods=["PUT", "DELETE"])
@jwt_required()
def change_share(document_id, share_id):
    user = current_user()
    document_access(document_id, user.id, ("owner",))
    entry = db.session.get(DocumentShare, share_id)
    if entry is None or entry.document_id != document_id:
        abort(404, "This collaborator no longer has access.")
    if request.method == "DELETE":
        log_activity(document_id, user.id, "revoked", recipient_id=entry.shared_with_user_id)
        db.session.delete(entry)
        db.session.commit()
        return "", 204
    permission = permission_from(json_object())
    if entry.permission != permission:
        entry.permission = permission
        log_activity(document_id, user.id, "permission_changed",
                     recipient_id=entry.shared_with_user_id, permission=permission)
        db.session.commit()
    return {"share": share_data(entry, True)}
