"""Run against a production frontend build with python -m tests.browser_smoke."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from flask import send_from_directory
from playwright.sync_api import expect, sync_playwright
from sqlalchemy.engine import URL
from werkzeug.serving import WSGIRequestHandler, make_server

from app import create_app
from seed import seed_accounts

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


class QuietHandler(WSGIRequestHandler):
    def log(self, kind, message, *args):
        if kind not in ("info",):
            super().log(kind, message, *args)


def login(page, base, email, password):
    page.goto(base + "/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="My documents")).to_be_visible()


def wait_saved(page):
    expect(page.get_by_text("Saved", exact=True)).to_be_visible(timeout=12_000)


def journey(browser, base):
    owner = browser.new_page(accept_downloads=True)
    guest = browser.new_page(viewport={"width": 390, "height": 844})
    stale = browser.new_page()
    newcomer = browser.new_page()
    errors = []
    for page in (owner, guest, stale, newcomer):
        page.on("pageerror", lambda error: errors.append(str(error)))

    newcomer.goto(base + "/register")
    newcomer.get_by_label("Name").fill("New Writer")
    newcomer.get_by_label("Email").fill("new-writer@example.com")
    newcomer.get_by_label("Password").fill("ExampleRegistration123")
    newcomer.get_by_role("button", name="Create account").click()
    expect(newcomer.get_by_text("No documents here yet")).to_be_visible()
    newcomer.get_by_role("button", name="Sign out").click()
    expect(newcomer.get_by_role("heading", name="Welcome back")).to_be_visible()
    print("PASS registration, empty workspace, and logout")

    login(owner, base, "owner@docspace.demo", "Owner@123")
    owner.get_by_role("button", name="New document").click()
    writes = []
    owner.on("request", lambda request: writes.append(request.post_data_json) if request.method == "PUT" else None)
    title = owner.get_by_label("Document title")
    expect(title).to_have_value("Untitled document")
    title.click()
    title.press("ControlOrMeta+a")
    title.press_sequentially("Product Requirements")
    expect(owner.get_by_text("Unsaved changes", exact=True)).to_be_visible()
    owner.get_by_label("Text style").select_option("1")
    owner.get_by_label("Document content").press_sequentially("Scope")
    owner.get_by_label("Document content").press("Enter")
    owner.get_by_role("button", name="Bullet list").click()
    owner.get_by_label("Document content").press_sequentially("Launch the editor")
    wait_saved(owner)
    assert writes and writes[-1]["title"] == "Product Requirements", writes
    document_url = owner.url
    owner.reload()
    expect(owner.get_by_label("Document title")).to_have_value("Product Requirements")
    expect(owner.locator(".rich-text h1")).to_have_text("Scope")
    expect(owner.locator(".rich-text li")).to_have_text("Launch the editor")
    print("PASS rich text, autosave, reopen, and persistent session")

    owner.get_by_role("button", name="Share", exact=True).click()
    owner.get_by_label("Registered email").fill("collaborator@docspace.demo")
    owner.get_by_role("dialog").get_by_role("button", name="Share", exact=True).click()
    expect(owner.get_by_text("Access granted.")).to_be_visible()
    owner.get_by_role("button", name="Close").click()

    login(guest, base, "collaborator@docspace.demo", "Collaborator@123")
    guest.get_by_role("button", name="Shared with me").click()
    guest.get_by_role("link", name="Product Requirements").click()
    expect(guest.get_by_label("Document content")).to_have_attribute("contenteditable", "false")
    expect(guest.get_by_role("group", name="Document formatting")).to_have_count(0)
    guest.get_by_role("button", name="People").click()
    expect(guest.get_by_role("dialog").get_by_text("Demo Owner")).to_be_visible()
    guest.get_by_role("button", name="Close").click()
    guest.get_by_role("link", name="Back to documents").click()
    guest.get_by_role("button", name="Shared with me").click()
    guest.get_by_role("link", name="Sample · Editorial checklist").click()
    expect(guest.get_by_label("Document content")).to_have_attribute("contenteditable", "true")
    guest.get_by_label("Document title").fill("Edited checklist")
    wait_saved(guest)

    owner.get_by_role("button", name="Share", exact=True).click()
    owner.get_by_role("button", name="Remove Demo Collaborator").click()
    owner.get_by_role("button", name="Remove access").click()
    expect(owner.get_by_text("Access removed.")).to_be_visible()
    owner.get_by_role("button", name="Close").click()
    guest.goto(document_url)
    expect(guest.get_by_role("alert")).to_contain_text("no longer have access")
    print("PASS separate mobile viewer and editor sessions, collaborator visibility, and revocation")

    login(stale, base, "owner@docspace.demo", "Owner@123")
    stale.goto(document_url)
    expect(stale.get_by_label("Document title")).to_have_value("Product Requirements")

    attempts = []
    route_path = "**/api/documents/" + document_url.rsplit("/", 1)[-1]
    def interrupt_once(route):
        if route.request.method == "PUT":
            attempts.append(1)
            if len(attempts) == 1:
                route.abort("internetdisconnected")
                return
        route.continue_()

    owner.route(route_path, interrupt_once)
    owner.get_by_label("Document title").fill("Product Requirements Revised")
    expect(owner.get_by_text("Save failed", exact=True)).to_be_visible()
    wait_saved(owner)
    assert len(attempts) == 2
    owner.unroute(route_path, interrupt_once)
    owner.get_by_label("Document title").fill("Product Requirements Final")
    expect(owner.get_by_text("Unsaved changes", exact=True)).to_be_visible()
    wait_saved(owner)
    pending = []

    def hold_first_save(route):
        if route.request.method == "PUT" and not pending:
            pending.append(route)
        else:
            route.continue_()

    owner.route(route_path, hold_first_save)
    with owner.expect_request(lambda request: request.method == "PUT" and request.url.endswith(route_path[2:])):
        owner.get_by_label("Document title").fill("Pending draft")
    expect(owner.get_by_text("Saving…", exact=True)).to_be_visible()
    owner.get_by_label("Document title").fill("Latest draft")
    assert pending
    pending[0].continue_()
    wait_saved(owner)
    expect(owner.get_by_label("Document title")).to_have_value("Latest draft")
    owner.unroute(route_path, hold_first_save)
    owner.reload()
    expect(owner.get_by_label("Document title")).to_have_value("Latest draft")
    stale.get_by_label("Document title").fill("Older draft")
    expect(stale.get_by_role("alert")).to_contain_text("A newer version")
    stale.get_by_role("link", name="Back to documents").click()
    expect(stale.get_by_role("dialog", name="Leave with unsaved changes?")).to_be_visible()
    stale.get_by_role("button", name="Keep editing").click()
    expect(stale.get_by_label("Document title")).to_have_value("Older draft")
    print("PASS interrupted and in-flight saves, stale save protection, and navigation guard")

    owner.get_by_role("button", name="Version history and activity").click()
    history = owner.get_by_role("dialog")
    history.get_by_role("button", name="Activity", exact=True).click()
    expect(history.get_by_text("removed access for Demo Collaborator")).to_be_visible()
    history.get_by_role("button", name="Versions", exact=True).click()
    history.get_by_role("button", name="Version 2 Product Requirements", exact=False).click()
    expect(history.locator(".version-preview h1")).to_have_text("Scope")
    history.get_by_role("button", name="Restore as a new version").click(timeout=5000)
    expect(owner.get_by_text("Version restored.")).to_be_visible()
    expect(owner.get_by_label("Document title")).to_have_value("Product Requirements")

    owner.get_by_role("button", name="Export document").click()
    with owner.expect_download() as downloaded:
        owner.get_by_role("button", name="Markdown (.md)").click()
    assert "# Scope" in Path(downloaded.value.path()).read_text(encoding="utf-8")
    owner.get_by_role("button", name="Export document").click()
    with owner.expect_download() as downloaded:
        owner.get_by_role("button", name="HTML (.html)").click()
    assert "<h1>Scope</h1>" in Path(downloaded.value.path()).read_text(encoding="utf-8")
    print("PASS history, activity, restore, and both exports")

    owner.get_by_role("link", name="Back to documents").click()
    owner.get_by_role("button", name="Import", exact=True).click()
    owner.get_by_label("Choose a file").set_input_files({
        "name": "Launch notes.md", "mimeType": "text/markdown", "buffer": b"# Launch\n\n- Checklist",
    })
    owner.get_by_role("button", name="Import document").click()
    expect(owner.locator(".rich-text h1")).to_have_text("Launch")
    owner.get_by_role("link", name="Back to documents").click()
    owner.get_by_role("searchbox", name="Search document titles").fill("launch notes")
    expect(owner.get_by_role("link", name="Launch notes")).to_be_visible()
    expect(owner.get_by_role("link", name="Product Requirements")).to_have_count(0)
    owner.get_by_role("button", name="Delete Launch notes").click()
    owner.get_by_role("button", name="Delete document", exact=True).click()
    expect(owner.get_by_text("No matching documents")).to_be_visible()
    print("PASS Markdown import, title search, and delete")
    assert not errors, errors


def main():
    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the frontend before running browser checks.")
    with TemporaryDirectory() as temporary:
        app = create_app({
            "SQLALCHEMY_DATABASE_URI": URL.create("sqlite", database=str(Path(temporary) / "test.sqlite")),
            "RATELIMIT_ENABLED": False,
        })
        with app.app_context():
            seed_accounts()

        @app.get("/")
        @app.get("/<path:path>")
        def frontend(path="index.html"):
            return send_from_directory(DIST, path if (DIST / path).is_file() else "index.html")

        server = make_server("127.0.0.1", 0, app, request_handler=QuietHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chrome")
                journey(browser, f"http://127.0.0.1:{server.server_port}")
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            with app.app_context():
                from app.models import db
                db.engine.dispose()


if __name__ == "__main__":
    main()
