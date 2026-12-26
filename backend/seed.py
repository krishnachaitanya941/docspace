from werkzeug.security import generate_password_hash

from app import create_app
from app.auth import find_user
from app.documents import insert_document, log_activity
from app.models import db, DocumentShare, User

ACCOUNTS = (
    ("Demo Owner", "owner@docspace.demo", "Owner@123"),
    ("Demo Collaborator", "collaborator@docspace.demo", "Collaborator@123"),
)


def seed_accounts():
    added = []
    for name, email, password in ACCOUNTS:
        if find_user(email) is None:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            added.append(user)
    if len(added) == 2:
        owner, collaborator = added
        document = insert_document(owner, "Sample · Editorial checklist",
                                   "<h1>Editorial checklist</h1><ul><li><p>Review the title and opening paragraph.</p></li></ul>")
        db.session.add(DocumentShare(document_id=document.id, user=collaborator, permission="editor"))
        log_activity(document.id, owner.id, "shared", recipient_id=collaborator.id, permission="editor")
    db.session.commit()


if __name__ == "__main__":
    with create_app().app_context():
        seed_accounts()
    print("Demo accounts are available.")
