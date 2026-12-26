import nh3
from flask import abort

MAX_HTML = 20 * 1024 * 1024
TAGS = {"p", "h1", "h2", "h3", "strong", "b", "em", "i", "u", "s", "del", "strike",
        "ul", "ol", "li", "br", "blockquote", "pre", "code", "hr", "a"}


def sanitize(value):
    if not isinstance(value, str):
        abort(400, "Document content must be HTML text.")
    try:
        size = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        abort(400, "Document content must use valid Unicode.")
    if size > MAX_HTML:
        abort(413, "This document exceeds the save limit.")
    return nh3.clean(value, tags=TAGS, clean_content_tags={"script", "style"},
                     attributes={"a": {"href", "title"}, "ol": {"start"}},
                     url_schemes={"http", "https", "mailto"}) or "<p></p>"
