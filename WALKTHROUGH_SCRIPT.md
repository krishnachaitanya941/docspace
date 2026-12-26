# DocSpace walkthrough

Allow about four minutes. Start with the API and web frontend running and a freshly seeded database. Have the collaborator account open in a separate browser profile.

**0:00–0:35 — Workspace**

“This is DocSpace, a workspace for writing and sharing documents. I’m signed in as Demo Owner. My documents lists what I own. Shared with me shows documents other people have invited me to, and Recent orders documents by their last update.”

Click **New document** and enter **Product Requirements**.

**0:35–1:20 — Write and reopen**

“I’ll give this document a scope heading, then add a short list of requirements. When I stop typing, DocSpace saves the draft automatically.”

Choose Heading 1, type “Scope”, then enter a bulleted list with “Publish release notes” and “Review collaborator access”. Wait for **Saved** and refresh. Point to the title, heading and list.

**1:20–1:50 — Import**

“Existing notes can come in as UTF-8 text or Markdown. I’ll import the sample Markdown file.”

Return to the dashboard and import `examples/launch-notes.md`. Show the heading and list in the new document.

**1:50–3:05 — Verify permissions**

“I want someone to read the requirements and edit a different document.”

Open **Product Requirements** and grant `collaborator@docspace.demo` the Viewer role. Switch to the collaborator profile and open it from **Shared with me**. Show the Viewer badge and read-only canvas. Open **Sample · Editorial checklist**, add a list item and wait for **Saved**. Switch back to the owner profile, revoke the Viewer share and reload the collaborator’s requirements URL. Show the access message.

**3:05–3:50 — History and export**

“The owner can see when the requirements were changed, shared and revoked. The version list lets me preview a saved version and restore it as a new entry.”

In the owner account, open **Version history and activity**. Show the activity panel, preview a version, then download the current document as Markdown or HTML.

**3:50–4:10 — Engineering wrap-up**

“The API checks access on every document request. Saves include a version so an older draft cannot overwrite newer work. SQLite stores documents, snapshots and access changes. The repository includes local startup, reviewer credentials, an API test suite and a browser smoke check.”
