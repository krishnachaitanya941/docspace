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

The API listens at `http://127.0.0.1:5000`. Startup and seeding create tables automatically. Leave `DATABASE_URL` unset for local SQLite at `backend/instance/docspace.sqlite`. The signing secret lasts for the PowerShell session. Reuse the same value to retain existing sessions across server restarts.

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

React, TypeScript, Vite, Tailwind CSS, React Router, Tiptap and Lucide power the frontend. The API uses Flask, SQLAlchemy, Flask-JWT-Extended and Werkzeug, with SQLite locally and PostgreSQL through psycopg on Render. Flask verifies document access on each request, validates saves against the current version and sanitizes document HTML. The editor debounces and serializes writes. See [Architecture](ARCHITECTURE.md) and [Engineering decisions](DECISIONS.md).

## Environment

| Variable | Where | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | API | Secret PostgreSQL connection URL. Required in production. Takes precedence over `DATABASE_PATH`. Both `postgres://` and `postgresql://` select psycopg. |
| `DATABASE_PATH` | API | Optional local SQLite file path when `DATABASE_URL` is unset. Defaults to `backend/instance/docspace.sqlite`. |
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

## Deploy for free with Render and Neon

The [Blueprint](render.yaml) provisions a Render Free Python web service and a free static Vite frontend. Neon Free PostgreSQL holds the data across Render restarts. Existing SQLite data stays in the local file. Moving existing rows to Neon is a separate migration.

1. Create a **Free** project in the Neon Console. In **Connect**, select a database and a role that can create tables. Copy the connection URL with its TLS options intact. The direct URL is sufficient for this single-worker service. [Neon connection guide](https://neon.com/docs/connect/connect-from-any-app)
2. Push the repository to your Git host and connect it in Render under **New → Blueprint**. Enter the Neon URL as the backend’s secret `DATABASE_URL`. The Blueprint sets `DOCSPACE_ENV=production`, generates `JWT_SECRET_KEY`, and uses `/api/health` to check the API and database connection. The application creates tables at startup. [Render Blueprint reference](https://render.com/docs/blueprint-spec)
3. Set the backend’s `CORS_ORIGINS` to the exact HTTPS origin of the Render static site and the frontend’s `VITE_API_BASE_URL` to the exact HTTPS origin of the API, without `/api`. If Render has yet to assign the URLs during Blueprint creation, use placeholder origins such as `https://web.example.invalid` and `https://api.example.invalid`. Replace them in each service’s Environment settings, then redeploy both. The frontend reads its API origin at build time.
4. Visit the backend’s `/api/health` and wait for `{"status":"ok"}`. Open the static site, register, create a document and refresh the editor URL. To check durability on your deployment, restart the API and reopen the document.

### Optional demo accounts on Neon

For an isolated assessment demo, run the existing seed script locally against the same Neon URL. The demo credentials are public. Use a dedicated PowerShell session after installing the backend requirements. Render Free web services lack shell access. [Render Free limitations](https://render.com/docs/free)

```powershell
Set-Location backend
$neonUrl = Read-Host 'Neon connection URL' -AsSecureString
$env:DATABASE_URL = [pscredential]::new('neon', $neonUrl).GetNetworkCredential().Password
try {
    .\.venv\Scripts\python.exe seed.py
} finally {
    Remove-Item Env:\DATABASE_URL
    $neonUrl.Dispose()
}
```

### Free-tier behavior

- Render spins the API down after 15 minutes without inbound traffic. It can take about a minute to wake, so the first request from the app can time out. Open the API’s `/api/health`, wait for it to respond, then retry in the app. Render Free also limits instance hours, bandwidth and build usage. Its filesystem is temporary. [Render Free limits](https://render.com/docs/free)
- Neon Free can suspend compute after five minutes of inactivity. The next database connection wakes it and may add latency. Compute, storage and transfer have free allowances. Document history stores full snapshots, so monitor storage and transfer if you use the demo heavily. [Neon Free plan limits](https://neon.com/docs/introduction/plans)

See the [verification record](ASSESSMENT_READINESS.md) for the SQLite and PostgreSQL configuration checks.

## Known limitations

Collaboration uses saved versions. Simultaneous editors receive conflict feedback and can download their draft. Drafts remain in the open tab until saved or downloaded. Version snapshots grow with saved changes, and the activity view displays the latest 100 visible entries. Markdown export preserves basic structure but may lose formatting that Markdown cannot express. Authentication rate limits are per trusted request address and reset with the API process.
