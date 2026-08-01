"""Master-catalog classification with a genuine "pending" discovery flow.

A code (item or warehouse) seen in a raw export that isn't in the
"classified" master list gets flagged as pending — not silently dropped,
not guessed — mirroring how a real ERP integration accumulates new
codes over time that a human still needs to review and classify.
"""

import csv
import os


def load_lookup(path: str, key_field: str, value_fields: list[str]) -> dict[str, dict]:
    lookup = {}
    if not os.path.exists(path):
        return lookup
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lookup[row[key_field]] = {field: row[field] for field in value_fields}
    return lookup


def load_pending_codes(path: str, key_field: str) -> set[str]:
    codes = set()
    if not os.path.exists(path):
        return codes
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            codes.add(row[key_field])
    return codes


class Classifier:
    """Classifies codes against a master lookup, tracking any code that
    isn't classified yet so it can be written to a pending list."""

    def __init__(self, classified_path: str, pending_path: str, key_field: str, value_fields: list[str]):
        self.key_field = key_field
        self.pending_path = pending_path
        self.lookup = load_lookup(classified_path, key_field, value_fields)
        self.known_pending = load_pending_codes(pending_path, key_field)
        self.newly_pending: set[str] = set()

    def classify(self, code: str) -> dict | None:
        if code in self.lookup:
            return self.lookup[code]
        if code not in self.known_pending:
            self.newly_pending.add(code)
        return None

    def save_pending(self) -> int:
        """Writes the full pending list (previously known + newly found)
        back to disk. Returns how many NEW codes were discovered this run."""
        all_pending = sorted(self.known_pending | self.newly_pending)
        os.makedirs(os.path.dirname(self.pending_path) or ".", exist_ok=True)
        with open(self.pending_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[self.key_field])
            writer.writeheader()
            for code in all_pending:
                writer.writerow({self.key_field: code})
        return len(self.newly_pending)
