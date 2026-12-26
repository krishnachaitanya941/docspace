from html import escape

from flask import Blueprint, abort
from flask_jwt_extended import jwt_required
from markdownify import markdownify
from sqlalchemy import or_

from .auth import current_user, json_object
from .documents import document_access, save_document
from .models import DocumentActivity, DocumentVersion, db, timestamp
from .rich_text import sanitize

history = Blueprint("history", __name__, url_prefix="/api/documents/<int:document_id>")


@history.get("/versions")
@jwt_required()
def versions(document_id):
    document, _ = document_access(document_id, current_user().id)
    rows = db.session.execute(db.select(
        DocumentVersion.version, DocumentVersion.title, DocumentVersion.created_at,
    ).where(DocumentVersion.document_id == document_id).order_by(DocumentVersion.version.desc()))
    items = [{"version": version, "title": title, "createdAt": timestamp(created)}
             for version, title, created in rows]
    if not items:
        items.append({"version": document.version, "title": document.title,
                      "createdAt": timestamp(document.updated_at)})
    return {"versions": items}


@history.get("/versions/<int:version>")
@jwt_required()
def version_detail(document_id, version):
    document, _ = document_access(document_id, current_user().id)
    if version == document.version:
        return {"title": document.title, "content": sanitize(document.content)}
    snapshot = db.session.get(DocumentVersion, (document_id, version))
    if snapshot is None:
        abort(404, "This version is unavailable.")
    return {"title": snapshot.title, "content": sanitize(snapshot.content)}


@history.post("/versions/<int:version>/restore")
@jwt_required()
def restore(document_id, version):
    user = current_user()
    document, role = document_access(document_id, user.id, ("owner", "editor"))
    snapshot = db.session.get(DocumentVersion, (document_id, version))
    if snapshot is None:
        abort(404, "This version is unavailable.")
    return save_document(document, role, user.id, json_object().get("version"),
                         snapshot.title, sanitize(snapshot.content), event="restored")


@history.get("/activity")
@jwt_required()
def activity(document_id):
    user = current_user()
    _, role = document_access(document_id, user.id)
    query = db.select(DocumentActivity).where(DocumentActivity.document_id == document_id)
    if role != "owner":
        query = query.where(or_(DocumentActivity.recipient_id.is_(None), DocumentActivity.recipient_id == user.id))
    rows = db.session.scalars(query.order_by(DocumentActivity.id.desc()).limit(100))
    return {"activity": [{
        "id": row.id, "actor": row.actor.public(), "event": row.event,
        "recipient": row.recipient.public() if row.recipient else None,
        "permission": row.permission, "createdAt": timestamp(row.created_at),
    } for row in rows]}


@history.get("/export/<kind>")
@jwt_required()
def export(document_id, kind):
    document, _ = document_access(document_id, current_user().id)
    if kind not in ("html", "md"):
        abort(404, "Choose HTML or Markdown.")
    content = sanitize(document.content)
    if kind == "md":
        rendered = markdownify(content, heading_style="ATX", bullets="-")
    else:
        rendered = (
            '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'">'
            f'<title>{escape(document.title)}</title></head><body>\n{content}\n</body></html>\n'
        )
    return {"title": document.title, "content": rendered}
