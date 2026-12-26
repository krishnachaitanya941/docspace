# AI-assisted development

Codex inspected the workspace and the two supplied specs, queried public GitHub and official documentation, and implemented the application. It used the shell with RTK for local commands, Pytest for the Flask API suite, the Vite compiler and bundler, and Playwright with Chrome for the end-to-end checks.

The initial implementation used a shared rate limiter with app-factory configuration. Tests exposed that disabling it for a test app leaked into a later app instance. The final implementation creates a limiter per enabled app. Initial bundling put the editor and dashboard in one chunk. The editor is now loaded on entry to a document route.

The browser check exercised the real form, editor and separate sessions. An early automation attempt filled the document title before explicitly focusing the newly opened editor. The final journey waits for the initial title and uses keyboard input for the create-and-reopen check. The title field now saves from its input events and normalizes the value on blur.

The history check also exposed a save bug. The initial draft held the full document object at runtime, and merging it into the save response silently copied back the old version. The editor now keeps only title and HTML in the draft and explicitly advances the acknowledged version. The browser journey verifies consecutive saves without a reload.

The design intentionally uses saved versions and a single SQLite service. The source references informed individual decisions without importing reference implementations. API tests assert stored behavior and permissions, and the browser runner uses the production bundle with a temporary database. The [readiness report](ASSESSMENT_READINESS.md) records the checks and outstanding deployment verification.
