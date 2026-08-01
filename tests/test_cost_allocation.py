"""Tests for the cost-allocation formula in aggregate/build_blocks.py,
checked against hand-computed expected values."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "aggregate"))
from build_blocks import allocate_category_cost  # noqa: E402


class TestAllocateCategoryCost(unittest.TestCase):
    def test_known_values(self):
        # Category billed $4,000 out of $10,000 total billed value this
        # year -> 40% share. Total labor+overhead for the year is $5,000,
        # so this category's allocated overhead is $2,000. Quantity is
        # 1,000 kg, so rate_per_kg = 2000/1000 = $2.00.
        # unit_cost (direct) = billed_value/quantity = 4000/1000 = $4.00.
        # total_unit_cost = 4.00 + 2.00 = $6.00.
        result = allocate_category_cost(
            quantity_kg=1000, billed_value=4000, total_value_all_categories=10000, total_labor_overhead=5000
        )
        self.assertEqual(result["pct_share"], 40.0)
        self.assertEqual(result["allocated_cost"], 2000.0)
        self.assertEqual(result["rate_per_kg"], 2.0)
        self.assertEqual(result["unit_cost"], 4.0)
        self.assertEqual(result["total_unit_cost"], 6.0)

    def test_zero_quantity_does_not_crash(self):
        result = allocate_category_cost(
            quantity_kg=0, billed_value=0, total_value_all_categories=10000, total_labor_overhead=5000
        )
        self.assertEqual(result["rate_per_kg"], 0)
        self.assertEqual(result["unit_cost"], 0)
        self.assertEqual(result["total_unit_cost"], 0)

    def test_zero_total_value_does_not_crash(self):
        result = allocate_category_cost(
            quantity_kg=100, billed_value=0, total_value_all_categories=0, total_labor_overhead=5000
        )
        self.assertEqual(result["pct_share"], 0)
        self.assertEqual(result["allocated_cost"], 0)

    def test_bigger_share_means_more_allocated_overhead(self):
        small = allocate_category_cost(1000, 1000, 10000, 5000)
        big = allocate_category_cost(1000, 9000, 10000, 5000)
        self.assertGreater(big["allocated_cost"], small["allocated_cost"])


if __name__ == "__main__":
    unittest.main()
