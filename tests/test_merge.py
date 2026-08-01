"""Tests for aggregate/merge_data_js.py — the safe partial-file merge is the
whole point of this project, so it's tested directly against synthetic
data.js text, including the case that matters most: a block this pipeline
doesn't own must survive completely untouched."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "aggregate"))
from merge_data_js import count_braces, find_block_span, merge  # noqa: E402


class TestFindBlockSpan(unittest.TestCase):
    def test_finds_simple_block(self):
        text = 'before\nvar FOO = {"a": 1};\nafter'
        span = find_block_span(text, "FOO")
        self.assertIsNotNone(span)
        start, end = span
        self.assertEqual(text[start:end], 'var FOO = {"a": 1};')

    def test_returns_none_when_missing(self):
        text = "var OTHER = {};"
        self.assertIsNone(find_block_span(text, "FOO"))

    def test_handles_nested_braces(self):
        text = 'var FOO = {"a": {"b": {"c": 1}}, "d": 2};\nvar BAR = {};'
        start, end = find_block_span(text, "FOO")
        self.assertTrue(text[start:end].endswith("};"))
        self.assertNotIn("BAR", text[start:end])

    def test_brace_inside_string_does_not_break_matching(self):
        # A literal brace inside a quoted value must not be counted as a
        # real opening/closing brace — this is exactly the bug a naive
        # brace-counter (or line-based replace) would hit.
        text = 'var FOO = {"note": "contains { and } inside a string"};\nvar BAR = {};'
        start, end = find_block_span(text, "FOO")
        self.assertEqual(text[start:end], 'var FOO = {"note": "contains { and } inside a string"};')


class TestMerge(unittest.TestCase):
    def test_replaces_existing_block_in_place(self):
        text = 'var FOO = {"old": 1};\nvar MANUAL_NOTES = {"keep": "me"};'
        new_text, inserted, replaced = merge(text, {"FOO": {"new": 2}})
        self.assertEqual(inserted, 0)
        self.assertEqual(replaced, 1)
        self.assertIn('"new": 2', new_text)
        self.assertNotIn('"old": 1', new_text)

    def test_unrelated_block_survives_untouched(self):
        text = 'var FOO = {"old": 1};\nvar MANUAL_NOTES = {"keep": "me", "brace": "{}"};'
        new_text, _, _ = merge(text, {"FOO": {"new": 2}})
        self.assertIn('var MANUAL_NOTES = {"keep": "me", "brace": "{}"};', new_text)

    def test_inserts_missing_block_before_anchor(self):
        text = 'var MANUAL_NOTES = {"keep": "me"};'
        new_text, inserted, replaced = merge(text, {"FOO": {"new": 2}})
        self.assertEqual(inserted, 1)
        self.assertEqual(replaced, 0)
        self.assertIn("var FOO", new_text)
        # FOO must appear before MANUAL_NOTES (inserted before the anchor)
        self.assertLess(new_text.index("var FOO"), new_text.index("MANUAL_NOTES"))

    def test_second_merge_replaces_not_duplicates(self):
        text = 'var MANUAL_NOTES = {"keep": "me"};'
        first, inserted1, replaced1 = merge(text, {"FOO": {"v": 1}})
        second, inserted2, replaced2 = merge(first, {"FOO": {"v": 2}})
        self.assertEqual((inserted1, replaced1), (1, 0))
        self.assertEqual((inserted2, replaced2), (0, 1))
        self.assertEqual(second.count("var FOO"), 1)  # not duplicated
        self.assertIn('"v": 2', second)

    def test_brace_balance_stays_correct_after_merge(self):
        text = 'var MANUAL_NOTES = {"keep": "me"};'
        new_text, _, _ = merge(text, {"FOO": {"a": {"b": 1}}, "BAZ": {}})
        open_count, close_count = count_braces(new_text)
        self.assertEqual(open_count, close_count)


if __name__ == "__main__":
    unittest.main()
