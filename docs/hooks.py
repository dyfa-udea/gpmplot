"""MkDocs hook: build the pages from the repository's Markdown files.

A page that holds only ``--8<-- "FILE.md"`` shows that file of the repository
root, so the documents are written once. Relative links to files that are not
pages of the site are pointed at the repository on GitHub.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/dyfa-udea/gpmplot/blob/master/"
#: Repository files shown as pages of the site.
SITE_PAGES = {"README.md", "PARAMETERS.md", "ARCHITECTURE.md", "CONTRIBUTING.md"}
INCLUDE = re.compile(r'^--8<-- "([^"]+)"\s*$', re.M)
LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)#\s]+)(#[^)\s]*)?\)")


def on_page_markdown(markdown, **kwargs):
    """Insert the included files, then rewrite links that leave the site."""
    markdown = INCLUDE.sub(lambda match: (ROOT / match[1]).read_text(encoding="utf-8"), markdown)
    # README.md links with full GitHub addresses, so they also work on PyPI.
    for page in SITE_PAGES:
        markdown = markdown.replace(f"]({REPOSITORY}{page}", f"]({page}")

    def target(match):
        path, anchor = match[1], match[2] or ""
        if path == "README.md":
            return f"](index.md{anchor})"
        if path in SITE_PAGES:
            return match[0]
        return f"]({REPOSITORY}{path}{anchor})"

    return LINK.sub(target, markdown)
