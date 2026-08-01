"""Tests for transform/classify.py — new codes must be genuinely discovered
and flagged, not silently dropped or guessed."""

import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "transform"))
from classify import Classifier  # noqa: E402


def write_csv(path, fieldnames, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class TestClassifier(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.classified_path = os.path.join(self.tmpdir.name, "classified.csv")
        self.pending_path = os.path.join(self.tmpdir.name, "pending.csv")
        write_csv(
            self.classified_path,
            ["Code", "Category"],
            [{"Code": "A1", "Category": "MECHANICAL"}, {"Code": "A2", "Category": "ELECTRICAL"}],
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_known_code_returns_lookup(self):
        clf = Classifier(self.classified_path, self.pending_path, "Code", ["Category"])
        result = clf.classify("A1")
        self.assertEqual(result, {"Category": "MECHANICAL"})

    def test_unknown_code_returns_none_and_is_flagged(self):
        clf = Classifier(self.classified_path, self.pending_path, "Code", ["Category"])
        result = clf.classify("A99")
        self.assertIsNone(result)
        self.assertIn("A99", clf.newly_pending)

    def test_already_pending_code_is_not_re_flagged_as_new(self):
        write_csv(self.pending_path, ["Code"], [{"Code": "A99"}])
        clf = Classifier(self.classified_path, self.pending_path, "Code", ["Category"])
        result = clf.classify("A99")
        self.assertIsNone(result)
        self.assertNotIn("A99", clf.newly_pending)  # already known, not "new"

    def test_save_pending_writes_union_and_returns_new_count_only(self):
        write_csv(self.pending_path, ["Code"], [{"Code": "OLD1"}])
        clf = Classifier(self.classified_path, self.pending_path, "Code", ["Category"])
        clf.classify("OLD1")  # already pending
        clf.classify("NEW1")  # genuinely new
        clf.classify("NEW2")  # genuinely new

        new_count = clf.save_pending()
        self.assertEqual(new_count, 2)

        with open(self.pending_path, newline="", encoding="utf-8") as f:
            saved_codes = {row["Code"] for row in csv.DictReader(f)}
        self.assertEqual(saved_codes, {"OLD1", "NEW1", "NEW2"})

    def test_missing_files_start_empty_not_crash(self):
        clf = Classifier(
            os.path.join(self.tmpdir.name, "nope.csv"),
            os.path.join(self.tmpdir.name, "nope_pending.csv"),
            "Code",
            ["Category"],
        )
        self.assertIsNone(clf.classify("ANYTHING"))
        self.assertIn("ANYTHING", clf.newly_pending)


if __name__ == "__main__":
    unittest.main()
