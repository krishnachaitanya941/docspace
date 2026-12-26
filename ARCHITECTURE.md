# Architecture

## Request flow

React Router handles authenticated workspace and editor views. The client calls the Flask JSON API through `frontend/src/api.ts`. Flask uses an app factory for deployment and test configuration. Auth, documents, and history each have a route module. The same SQLAlchemy models store documents, permissions, snapshots and actions in local SQLite or hosted PostgreSQL.

## Database

- `user` stores unique normalized emails, display names, password hashes and creation timestamps.
- `document` stores HTML, its owner foreign key, title, version and timestamps. Document IDs are never reused, so a stale editor cannot target a replacement document after deletion.
- `document_share` holds a unique document and recipient pair, with a checked Viewer or Editor permission. The owner comes from the document record.
- `document_version` keeps title and content under a composite key of document ID and version. A save that changes the current draft writes one snapshot. Restoring a different draft appends a version. Document deletion cascades through shares, history and activity.
- `document_activity` records an actor, optional recipient, event and timestamp. It covers creation, updates, restores, shares, permission changes and revocation. Owners see document-wide actions. Other current readers see document actions and access changes involving themselves. The query returns the latest 100 visible entries.
- `revoked_token` contains logged-out token IDs and expiry times. Logout removes expired revocations.

SQLite foreign keys are enabled per connection. WAL and a busy timeout support short concurrent operations. On Render Free, `DATABASE_URL` selects PostgreSQL through psycopg. SQLAlchemy checks pooled connections before reuse. Both databases use the same table initialization and seed script.

## Authentication and permissions

Werkzeug hashes passwords with its scrypt default. The API issues seven-day JWTs with string user IDs. The frontend stores the token locally, verifies it on app startup and sends it in the Authorization header. Logout revokes the token in the database. Register and login have per-address process-local limits. Through a verified reverse proxy, `TRUST_PROXY` can forward the client address. Deploy with one worker to keep a single rate-limit bucket for each client address.

A document read resolves the current account to Owner, Editor or Viewer. Only owners delete and manage shares. Owners and editors write and restore. All current readers can see document history and export. Nonmembers receive an unavailable response. The atomic update checks the expected version and current write permission in SQL, so revocation or a competing save cannot slip between the initial read and the write.

## Saving and import

The editor retains the latest draft and the last acknowledged version. It waits 700 ms after edits and sends one request at a time. A successful response advances the version using the exact draft sent. If edits arrived during that request, the next request uses the latest draft. Transient failures get three retries at increasing intervals and can also retry when the browser comes online. A repeated request whose draft already matches the next version is acknowledged without adding a snapshot. A different stale draft receives HTTP 409 and remains available for download.

The import endpoint limits the file to 2 MiB and checks its extension and UTF-8 content. TXT is escaped and turned into paragraphs. Markdown is parsed with raw HTML disabled. Both paths use the same HTML allowlist and create an ordinary document. Export uses the saved HTML and converts basic structure through markdownify for Markdown.

## Security review

The API uses parameterized ORM statements and database-backed authorization, including share ownership and duplicate checks. The allowlist strips unsupported tags and attributes and admits HTTP, HTTPS and mailto link schemes. React escapes user names and titles. History previews and exports use sanitized HTML. Local Storage improves persistence and makes sanitization important because script running on the frontend origin could read the bearer token. Production requires a separate signing secret, HTTPS hosting, and explicit CORS origins. API responses use no-store.

The assessment deployment uses a single instance. Production hardening candidates include short-lived sessions with refresh-token rotation, a shared rate-limit store for multiple workers, schema migrations, retention policies, and tested backups. Live co-editing would require a synchronization protocol beyond compare-and-swap saves.

## References consulted

- Tiptap’s headless model and Novel’s React/Tiptap composition informed the separation of the formatting toolbar from the document body. [Tiptap](https://github.com/ueberdosis/tiptap) · [Novel](https://github.com/steven-tey/novel)
- Etherpad and HedgeDoc illustrate focused collaboration experiences. DocSpace treats simultaneous editing as a version conflict because its storage model is a saved document. [Etherpad](https://github.com/ether/etherpad) · [HedgeDoc](https://github.com/hedgedoc/hedgedoc)
- The Flask tutorial’s instance configuration and the JWT documentation’s ORM user lookup informed app creation and per-request identity. [Flask tutorial source](https://github.com/pallets/flask/blob/main/examples/tutorial/flaskr/__init__.py) · [Flask-JWT-Extended example](https://flask-jwt-extended.readthedocs.io/en/stable/automatic_user_loading.html)
- Teedy’s documented permissions, versions and audit log informed the decision to keep access, saved snapshots and activity separate. [Teedy](https://github.com/sismics/docs)
