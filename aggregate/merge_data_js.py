"""Safely merges freshly-computed data blocks into docs/data.js without
touching anything else in that file — including blocks this pipeline
doesn't own (e.g. hand-maintained notes for a second site/region).

Key idea: find each `var NAME = {...};` span by brace-balance matching
(tracking string literals so a brace inside a quoted string doesn't
confuse the count), not by line number or a naive string replace — so the
merge survives reformatting and doesn't care where in the file a block
lives. A block that doesn't exist yet gets inserted once, right before a
stable anchor; one that already exists gets its span replaced in place.
Every write is preceded by a timestamped backup, and a brace-balance count
is checked before declaring success — the same safety net a hand-edited
generated file needs.
"""

import json
import os
import re
from datetime import datetime

DOCS_DIR = os.path.join(os.path.dirname(__file__), "..", "docs")
DATA_JS_PATH = os.path.join(DOCS_DIR, "data.js")
BACKUP_DIR = os.path.join(DOCS_DIR, "backups")

# A block this pipeline does NOT own (e.g. hand-maintained notes for a
# second site/region) — new blocks are inserted right before it if they
# don't exist yet, and it must never itself be touched by the merge.
INSERT_ANCHOR = "MANUAL_NOTES"


def find_block_span(text: str, var_name: str) -> tuple[int, int] | None:
    """Returns (start, end) covering `var NAME = {...};` (end is exclusive,
    just past the semicolon), or None if the block isn't found."""
    match = re.search(rf"var\s+{re.escape(var_name)}\s*=\s*", text)
    if match is None:
        return None

    start = match.start()
    pos = match.end()
    if pos >= len(text) or text[pos] != "{":
        raise ValueError(f"Expected '{{' right after 'var {var_name} =' at position {pos}")

    depth = 0
    in_string = None  # None, or the quote character currently open
    i = pos
    while i < len(text):
        char = text[i]
        if in_string:
            if char == "\\":
                i += 2
                continue
            if char == in_string:
                in_string = None
        elif char in ("'", '"'):
            in_string = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                if end < len(text) and text[end] == ";":
                    end += 1
                return start, end
        i += 1

    raise ValueError(f"Unbalanced braces while scanning block '{var_name}'")


def count_braces(text: str) -> tuple[int, int]:
    return text.count("{"), text.count("}")


def merge(existing_text: str, blocks: dict) -> tuple[str, int, int]:
    """blocks maps var name -> JSON-serializable value. Iterates over the
    keys actually passed in (not a fixed list) so this stays correct for
    any caller, production or test."""
    text = existing_text
    inserted = 0
    replaced = 0
    to_insert = []

    for name, value in blocks.items():
        serialized = f"var {name} = {json.dumps(value, indent=2)};"
        span = find_block_span(text, name)
        if span is None:
            to_insert.append(serialized)
            inserted += 1
        else:
            start, end = span
            text = text[:start] + serialized + text[end:]
            replaced += 1

    if to_insert:
        anchor_span = find_block_span(text, INSERT_ANCHOR)
        insertion_point = anchor_span[0] if anchor_span else len(text)
        block_text = "\n\n".join(to_insert) + "\n\n"
        text = text[:insertion_point] + block_text + text[insertion_point:]

    return text, inserted, replaced


def merge_into_file(blocks: dict) -> dict:
    if os.path.exists(DATA_JS_PATH):
        with open(DATA_JS_PATH, "r", encoding="utf-8") as f:
            existing_text = f.read()
    else:
        # First run ever: seed the file with just the unrelated hand-authored
        # block, so the "leave what we don't own alone" behavior is provable
        # from the very first merge.
        existing_text = (
            "// Manual notes for a second site, maintained by hand — the\n"
            "// merge step below must never touch this block.\n"
            "var MANUAL_NOTES = {\n"
            '  "site_b_status": "manually maintained, not part of this pipeline"\n'
            "};\n"
        )

    before_open, before_close = count_braces(existing_text)
    new_text, inserted, replaced = merge(existing_text, blocks)
    after_open, after_close = count_braces(new_text)

    if after_open != after_close:
        raise ValueError(
            f"Brace balance check failed after merge: {after_open} '{{' vs {after_close} '}}' "
            "-- aborting write to avoid corrupting docs/data.js"
        )

    os.makedirs(BACKUP_DIR, exist_ok=True)
    if os.path.exists(DATA_JS_PATH):
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        backup_path = os.path.join(BACKUP_DIR, f"data.js.{timestamp}.bak")
        with open(backup_path, "w", encoding="utf-8") as f:
            f.write(existing_text)

    with open(DATA_JS_PATH, "w", encoding="utf-8") as f:
        f.write(new_text)

    return {
        "inserted": inserted,
        "replaced": replaced,
        "braces_before": (before_open, before_close),
        "braces_after": (after_open, after_close),
    }


if __name__ == "__main__":
    from build_blocks import build_all_blocks

    blocks = build_all_blocks()
    js_blocks = {
        "ENTRIES_MONTHLY": blocks["entriesMonthly"],
        "EXITS_MONTHLY": blocks["exitsMonthly"],
        "ENTRIES_ANNUAL": blocks["entriesAnnual"],
        "EXITS_ANNUAL": blocks["exitsAnnual"],
        "COST_ANNUAL": blocks["costAnnual"],
        "METRICS": blocks["metrics"],
        "PENDING_SUMMARY": blocks["pendingSummary"],
    }
    result = merge_into_file(js_blocks)
    print(f"Inserted {result['inserted']} new block(s), replaced {result['replaced']} existing block(s).")
    print(f"Brace balance: {result['braces_before']} -> {result['braces_after']}")
