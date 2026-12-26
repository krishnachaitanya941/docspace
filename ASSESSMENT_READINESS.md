# Assessment readiness

## Local results

The Flask API suite passed **30 tests with zero failures** on Python 3.11.9. The TypeScript and Vite production build succeeded on Node.js 24.11.1. The Chrome browser journey passed against the production bundle using a temporary SQLite database. It exercised separate owner and collaborator sessions, including a 390 px mobile viewport for the collaborator.

| Feature | Status | Evidence |
| --- | --- | --- |
| Registration, login, protected routes, persistent session and logout | Implemented and verified | API authentication tests and Chrome registration, refresh and logout. |
| Demo credentials and sample editor access | Implemented and verified | Both accounts signed in through Chrome. The seed test verified existing passwords and revocations survive a repeated run. |
| Create, read, rename, update, reopen and delete | Implemented and verified | CRUD API tests and Chrome document creation, edit, reload and deletion. |
| Tiptap formatting | Implemented and verified | Chrome verified heading and list persistence. The toolbar provides bold, italic, underline, heading levels 1–3, paragraph, list controls, undo and redo. |
| Autosave and conflict handling | Implemented and verified | Chrome verified consecutive saves, a forced network failure and retry, newer edits while a request was in flight, and navigation blocking after a stale save. The API checked stale writes and idempotent retry after a lost response. |
| TXT and Markdown import | Implemented and verified | API tested both formats and rejected blank, non-UTF-8, unsupported and oversized input. Chrome imported Markdown into the editor. |
| Sharing, Viewer restrictions and Editor access | Implemented and verified | Chrome verified independent sessions, read-only Viewer UI, editor save, and owner revocation. Direct API tests verified update restrictions, private document isolation, permission changes and removal. |
| Search, document views and responsive layout | Implemented and verified | Chrome verified owned and shared documents, title filtering, and the collaborator paths at mobile width. Recent uses the same sorted API collection. |
| Version history and activity | Implemented and verified | Chrome previewed and restored a prior version, and displayed revocation activity. API tests checked preservation of history, restore permission, and collaborator activity visibility. |
| HTML and Markdown export | Implemented and verified | Chrome downloaded both formats. API tests verified formatted content and reader authorization. |
| SQLite persistence | Implemented and verified | A test opened two independent Flask app instances using the same configured file and retrieved the saved document. The mounted Render disk remains unverified. |
| Auth limits, rich-text sanitation and allowed origins | Implemented and verified | API checks covered login rate throttling, removal of unsupported markup, origin allowlisting and the no-store header. |
| Render configuration | Implemented but not fully verified | The Blueprint parsed locally. The build and API startup were exercised locally. Gunicorn on Render, the actual cross-origin deployment, and a mounted disk restart await a live deployment. |
| Live deployment, Drive folder and recorded walkthrough | Not implemented | The repository contains deployment instructions, submission placeholders, and a walkthrough script. |

## API test record

All cases below passed.

- **Authentication (5)** — registration, input validation, login, logout revocation, login rate limiting.
- **Documents (13)** — creation and retrieval, update and reopen, stale save protection, private and unauthenticated access, owner deletion, HTML allowlisting, Markdown import, TXT import, empty file, invalid UTF-8, unsupported extension, oversized file, and disk persistence across app instances.
- **History and export (5)** — editor restore with history retained, activity visibility, both export formats and export permissions, idempotent save replay, and document ID stability after deletion.
- **Setup (2)** — repeated demo seeding and CORS/cache configuration.
- **Sharing (5)** — share and list, Viewer restriction, Editor permission, permission update and revocation, and invalid shares.

## Remaining assessment checks

The automated browser pass used Chrome on Windows at desktop and mobile viewport sizes. Other browsers, assistive-technology behavior, and live Render operations were outside that pass. Use the [reviewer guide](README.md#reviewer-guide) and [walkthrough script](WALKTHROUGH_SCRIPT.md) for the hands-on review.
