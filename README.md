# DocSpace

DocSpace is a small workspace for writing and sharing documents. Create a document, format it, and share it with a registered user as a Viewer or Editor. The workspace also supports title search, TXT and Markdown import, document history, activity, and Markdown and HTML export.

## Run locally on Windows

Use Python 3.11 or newer and Node.js 24. Open PowerShell at the repository root.

**Terminal 1 — API**

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:JWT_SECRET_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
.\.venv\Scripts\python.exe seed.py
.\.venv\Scripts\python.exe run.py
```

The API listens at `http://127.0.0.1:5000`. Startup and seeding create tables automatically. The default database is `backend/instance/docspace.sqlite`. The PowerShell variable lasts for the terminal session. Reuse the same value to retain existing sessions across server restarts.

**Terminal 2 — Web**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Visit [DocSpace locally](http://localhost:5173). Vite forwards `/api` to Flask during development. Production serves the built frontend and the API separately.

## Reviewer guide

| Account | Email | Password |
| --- | --- | --- |
| Demo Owner | `owner@docspace.demo` | `Owner@123` |
| Demo Collaborator | `collaborator@docspace.demo` | `Collaborator@123` |

The seed command creates the two accounts if needed and leaves existing passwords alone. On a fresh database it also creates **Sample · Editorial checklist** with Editor access for the collaborator. Rerunning the script leaves collaborator changes and revocations in place.

1. Sign in as Demo Owner. Create **Product Requirements**, add a heading and a bulleted list, wait for **Saved**, then refresh.
2. Import [launch-notes.md](examples/launch-notes.md). The new document opens with its headings and list intact. Import accepts UTF-8 TXT, MD and MARKDOWN files up to 2 MB.
3. Return to **Product Requirements**. Choose **Share** and grant the collaborator Viewer access.
4. In a separate browser profile or private window, sign in as Demo Collaborator. Open **Shared with me**. Verify **Product Requirements** is read-only, then open **Sample · Editorial checklist**, make a change and wait for **Saved**.
5. In the owner session, open **Share** and remove the collaborator from **Product Requirements**. Reload the collaborator’s document and confirm it is unavailable.
6. As owner, open **Version history and activity**. Preview an older version and restore it, then export the latest saved copy as Markdown or HTML.

In the editor, use Ctrl/Cmd+B, I and U for marks, Ctrl/Cmd+Z for undo, and Ctrl/Cmd+S to flush a pending save. The toolbar exposes the same editing actions.

## Stack and architecture

React, TypeScript, Vite, Tailwind CSS, React Router, Tiptap and Lucide power the frontend. Flask, Flask-SQLAlchemy, SQLite, Flask-JWT-Extended and Werkzeug power the API. Flask verifies document access on each request, validates saves against the current version and sanitizes document HTML. The editor debounces and serializes writes. See [Architecture](ARCHITECTURE.md) and [Engineering decisions](DECISIONS.md).

## Environment

| Variable | Where | Purpose |
| --- | --- | --- |
| `DATABASE_PATH` | API | SQLite file path. Set an absolute path for a persistent disk. |
| `JWT_SECRET_KEY` | API | Stable random signing secret. Required in production and at least 32 characters. Local startup generates a process-local value when omitted. |
| `DOCSPACE_ENV` | API | Set to `production` to require the secret and use an empty default CORS allowlist. |
| `CORS_ORIGINS` | API | Comma-separated allowed frontend origins with scheme and without a trailing slash. Defaults to both local Vite origins in development. |
| `TRUST_PROXY` | API | Optional. Set to `1` only if the app sits directly behind one trusted proxy that sets the client IP header. |
| `VITE_API_BASE_URL` | Web build | Public API origin, without `/api`. Leave unset for local Vite development. |

## API overview

Use a bearer JWT for protected routes. Error bodies have an `error` string. Updates use the version returned by the previous read or write.

| Area | Routes |
| --- | --- |
| Sessions | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| Documents | `GET` and `POST /api/documents`, `GET`, `PUT` and `DELETE /api/documents/:id` |
| Import | `POST /api/documents/import` with multipart field `file` |
| Sharing | `POST /api/documents/:id/share`, `GET /api/documents/:id/shares`, `PUT` and `DELETE /api/documents/:id/shares/:share_id` |
| History | `GET /api/documents/:id/versions`, `GET /api/documents/:id/versions/:version`, `POST /api/documents/:id/versions/:version/restore` |
| Activity and export | `GET /api/documents/:id/activity`, `GET /api/documents/:id/export/:kind` (`md` or `html`) |
| Health | `GET /api/health` |

Document writes accept `title` and `content` (HTML). Update and restore require `version`. Sharing accepts `email` and `permission` (`viewer` or `editor`).

## Test and build

Run these from the repository root after installing dependencies.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -v
Pop-Location
npm.cmd --prefix frontend run build
```

To run the browser journey against the production build, install the optional Playwright dependency into the virtual environment. The runner uses installed Google Chrome, a loopback server, and a temporary SQLite file.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pip install playwright==1.66.1
.\.venv\Scripts\python.exe -m tests.browser_smoke
Pop-Location
```

See [Assessment readiness](ASSESSMENT_READINESS.md) for the verification record.

## Deploy on Render

The [Blueprint](render.yaml) describes a Python web service with a paid persistent disk and a static Vite frontend with a route rewrite. Connect your source repository to Render and use **New → Blueprint**, or create the two services with the settings in the Blueprint.

1. Create the backend with root directory `backend`. Build with `pip install -r requirements.txt` and start with `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 run:app`. Use `/api/health` for health checks. Keep one instance for SQLite and the in-process auth rate limiter.
2. Mount a paid persistent disk at `/var/data`. Set `DATABASE_PATH=/var/data/docspace.sqlite` and `DOCSPACE_ENV=production`. The Blueprint generates `JWT_SECRET_KEY`. If configuring manually, use a strong random value from your secret manager. Only files under the disk mount persist across deploys.
3. Create the static site with root directory `frontend`, build command `npm ci && npm run build`, and publish directory `dist`. Rewrite `/*` to `/index.html` so editor URLs load on refresh.
4. Once Render assigns the public URLs, set the frontend’s `VITE_API_BASE_URL` to the API origin and the backend’s `CORS_ORIGINS` to the frontend origin. Redeploy both services after setting the actual origins. A Blueprint can use temporary values for the prompted origins during creation, then replace them in each service’s Environment page.
5. If deploying an isolated assessment demo, run `python seed.py` from the backend root in the Render Shell after the persistent disk is mounted. The demo passwords are public. Use private test credentials for production data.
6. Visit `/api/health` on the backend, then verify login, an editor-page refresh, and a save across a service restart using the actual deployment.

Render hosting and the mounted disk have yet to be exercised. [Render Flask guide](https://render.com/docs/deploy-flask) · [Persistent disks](https://render.com/docs/disks) · [Blueprint reference](https://render.com/docs/blueprint-spec)

## Known limitations

Collaboration uses saved versions. Simultaneous editors receive conflict feedback and can download their draft. Drafts remain in the open tab until saved or downloaded. Version snapshots grow with saved changes, and the activity view displays the latest 100 visible entries. Markdown export preserves basic structure but may lose formatting that Markdown cannot express. Authentication rate limits are per trusted request address and reset with the API process.
