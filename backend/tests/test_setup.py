from werkzeug.security import check_password_hash, generate_password_hash

from app import create_app
from app.auth import find_user
from app.models import Document, DocumentShare, db
from seed import seed_accounts


def test_seed_credentials_and_repeatability(app):
    with app.app_context():
        seed_accounts()
        owner = find_user("owner@docspace.demo")
        collaborator = find_user("collaborator@docspace.demo")
        assert check_password_hash(owner.password_hash, "Owner@123")
        assert check_password_hash(collaborator.password_hash, "Collaborator@123")
        sample = db.session.scalar(db.select(Document))
        share = db.session.scalar(db.select(DocumentShare))
        assert sample.title == "Sample · Editorial checklist"
        assert (share.document_id, share.shared_with_user_id, share.permission) == (sample.id, collaborator.id, "editor")

        owner.password_hash = generate_password_hash("ChangedPassword123")
        db.session.delete(share)
        db.session.commit()
        seed_accounts()
        assert check_password_hash(find_user("owner@docspace.demo").password_hash, "ChangedPassword123")
        assert db.session.scalar(db.select(db.func.count()).select_from(Document)) == 1
        assert db.session.scalar(db.select(DocumentShare)) is None


def test_cors_origin_allowlist_and_cache_control(monkeypatch):
    allowed = "https://workspace.example"
    monkeypatch.setenv("CORS_ORIGINS", allowed)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    client = app.test_client()
    response = client.options("/api/documents", headers={
        "Origin": allowed, "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert response.headers["Access-Control-Allow-Origin"] == allowed
    assert "authorization" in response.headers["Access-Control-Allow-Headers"]
    assert response.headers["Cache-Control"] == "no-store"
    rejected = client.get("/api/health", headers={"Origin": "https://another.example"})
    assert "Access-Control-Allow-Origin" not in rejected.headers
