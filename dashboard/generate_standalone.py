"""Generates docs/standalone.html: a single self-contained copy of the
dashboard with data.js inlined, for sharing without the docs/ folder.

Uses re.sub with a callback (not a plain replacement string) to splice in
the data.js content — a plain string replacement would mis-interpret any
literal backslash or `\1`-style sequence that happens to appear inside the
JSON data as a regex backreference. A callback returns the text as-is,
regardless of what characters it contains.
"""

import os
import re

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
INDEX_PATH = os.path.join(BASE_DIR, "docs", "index.html")
DATA_JS_PATH = os.path.join(BASE_DIR, "docs", "data.js")
STANDALONE_PATH = os.path.join(BASE_DIR, "docs", "standalone.html")


def generate() -> None:
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        html = f.read()
    with open(DATA_JS_PATH, "r", encoding="utf-8") as f:
        data_js = f.read()

    inlined = f"<script>\n{data_js}\n</script>"
    new_html = re.sub(
        r'<script src="data\.js"></script>',
        lambda _match: inlined,
        html,
    )

    if new_html == html:
        raise ValueError('Could not find <script src="data.js"></script> to replace')

    with open(STANDALONE_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)

    print(f"Wrote {STANDALONE_PATH}")


if __name__ == "__main__":
    generate()
