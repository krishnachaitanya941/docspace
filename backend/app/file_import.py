from html import escape
from pathlib import Path

from flask import abort, request
from markdown_it import MarkdownIt

from .rich_text import sanitize

MAX_UPLOAD = 2 * 1024 * 1024
markdown = MarkdownIt("commonmark", {"html": False, "maxNesting": 20})


def read_upload():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        abort(400, "Choose a TXT or Markdown file.")
    name = Path(upload.filename.replace("\\", "/")).name
    suffix = Path(name).suffix.lower()
    if suffix not in (".txt", ".md", ".markdown"):
        abort(415, "Choose a TXT or Markdown file.")
    data = upload.stream.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        abort(413, "The file exceeds the 2 MB limit.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        abort(400, "Save the file as UTF-8 and try again.")
    if not text.strip() or any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        abort(400, "Choose a non-empty text file.")
    if suffix == ".txt":
        html = "".join(f"<p>{escape(line, quote=False)}</p>" for line in text.splitlines())
    else:
        html = markdown.render(text)
    return (Path(name).stem.strip()[:120] or "Imported document"), sanitize(html)
