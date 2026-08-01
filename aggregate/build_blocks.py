"""Reads the transformed source tables and produces the named data blocks
the dashboard needs: monthly/annual entries and exits by category, cost
allocation by category, and monthly flow metrics.

Cost allocation mirrors the classic "allocate shared overhead by revenue
share" pattern: each category's slice of total labor+overhead is
proportional to its share of billed value, then expressed as a per-kg rate.
"""

import csv
import os
from collections import defaultdict

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
TRANSFORMED_DIR = os.path.join(BASE_DIR, "data", "transformed")
MASTER_DIR = os.path.join(BASE_DIR, "data", "master")

CATEGORIES = ["MECHANICAL", "ELECTRICAL", "HYDRAULIC", "INSTRUMENTATION"]
MONTH_NAMES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# Destinations that count toward billed cost (internal consumption is not
# billed, so it's excluded here — same idea as excluding internal transfers
# from a "revenue by category" calculation).
BILLABLE_EXIT_TYPES = ["EXIT_SITE_A", "EXIT_SITE_B", "EXIT_CLIENT_BILLING"]


def _read_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _year_month(date_str: str) -> tuple[str, str]:
    year, month, _ = date_str.split("-")
    return year, MONTH_NAMES[int(month) - 1]


def _nested_add(d: dict, keys: tuple, amount: float) -> None:
    node = d
    for key in keys[:-1]:
        node = node.setdefault(key, {})
    node[keys[-1]] = round(node.get(keys[-1], 0) + amount, 2)


def build_entries_exits():
    transfers = _read_csv(os.path.join(TRANSFORMED_DIR, "transfers_clean.csv"))
    purchases = _read_csv(os.path.join(TRANSFORMED_DIR, "purchases_clean.csv"))
    consumption = _read_csv(os.path.join(TRANSFORMED_DIR, "consumption_clean.csv"))

    entries_monthly: dict = {}
    exits_monthly: dict = {}
    entries_annual: dict = {}
    exits_annual: dict = {}

    for row in transfers:
        if row["Classified"] != "True":
            continue
        kg = float(row["TotalWeightKg"])
        year, month = _year_month(row["Date"])
        category = row["Category"]

        if row["ToWarehouse"] == "WH-CENTRAL" and row["FromType"] in ("REGIONAL_A", "REGIONAL_B"):
            entry_type = f"ENTRY_{row['FromType']}"
            _nested_add(entries_monthly, (year, month, entry_type, category), kg)
            _nested_add(entries_annual, (year, entry_type, category), kg)
        elif row["FromWarehouse"] == "WH-CENTRAL" and row["ToType"] in ("SITE_A", "SITE_B", "INTERNAL"):
            exit_type = f"EXIT_{row['ToType']}"
            _nested_add(exits_monthly, (year, month, exit_type, category), kg)
            _nested_add(exits_annual, (year, exit_type, category), kg)

    for row in purchases:
        if row["Classified"] != "True":
            continue
        kg = float(row["TotalWeightKg"])
        year, month = _year_month(row["Date"])
        category = row["Category"]
        _nested_add(entries_monthly, (year, month, "ENTRY_PURCHASES", category), kg)
        _nested_add(entries_annual, (year, "ENTRY_PURCHASES", category), kg)

    for row in consumption:
        if row["Classified"] != "True":
            continue
        kg = float(row["TotalWeightKg"])
        year, month = _year_month(row["Date"])
        category = row["Category"]
        _nested_add(exits_monthly, (year, month, "EXIT_CLIENT_BILLING", category), kg)
        _nested_add(exits_annual, (year, "EXIT_CLIENT_BILLING", category), kg)

    return entries_monthly, exits_monthly, entries_annual, exits_annual


def allocate_category_cost(
    quantity_kg: float, billed_value: float, total_value_all_categories: float, total_labor_overhead: float
) -> dict:
    """Pure cost-allocation formula for one category/year, isolated so it's
    directly unit-testable with hand-picked numbers: shared labor/overhead is
    allocated proportional to each category's share of billed value, then
    expressed as a per-kg rate; direct cost per kg comes from billed value
    alone; the two together are the fully-loaded cost per kg."""
    pct_share = billed_value / total_value_all_categories if total_value_all_categories else 0
    allocated_cost = pct_share * total_labor_overhead
    rate_per_kg = allocated_cost / quantity_kg if quantity_kg else 0
    unit_cost = billed_value / quantity_kg if quantity_kg else 0
    total_unit_cost = unit_cost + rate_per_kg

    return {
        "quantity_kg": round(quantity_kg, 2),
        "billed_value": round(billed_value, 2),
        "pct_share": round(pct_share * 100, 1),
        "allocated_cost": round(allocated_cost, 2),
        "rate_per_kg": round(rate_per_kg, 4),
        "unit_cost": round(unit_cost, 4),
        "total_unit_cost": round(total_unit_cost, 4),
    }


def build_cost_allocation(exits_annual: dict) -> dict:
    cost_base_rows = _read_csv(os.path.join(MASTER_DIR, "cost_base.csv"))
    labor_overhead_by_year = defaultdict(float)
    for row in cost_base_rows:
        labor_overhead_by_year[row["Year"]] += float(row["Labor"]) + float(row["Overhead"])

    transfers = _read_csv(os.path.join(TRANSFORMED_DIR, "transfers_clean.csv"))
    consumption = _read_csv(os.path.join(TRANSFORMED_DIR, "consumption_clean.csv"))

    # Billed value and quantity per year/category/destination (excludes
    # EXIT_INTERNAL — internal consumption isn't billed).
    value_by_year_cat = defaultdict(lambda: defaultdict(float))
    kg_by_year_cat = defaultdict(lambda: defaultdict(float))
    by_destination = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))

    for row in transfers:
        if row["Classified"] != "True" or row["FromWarehouse"] != "WH-CENTRAL":
            continue
        if row["ToType"] not in ("SITE_A", "SITE_B"):
            continue
        year, _ = _year_month(row["Date"])
        category = row["Category"]
        value_by_year_cat[year][category] += float(row["TotalValue"])
        kg_by_year_cat[year][category] += float(row["TotalWeightKg"])
        by_destination[year][category][f"EXIT_{row['ToType']}"] += float(row["TotalWeightKg"])

    for row in consumption:
        if row["Classified"] != "True":
            continue
        year, _ = _year_month(row["Date"])
        category = row["Category"]
        value_by_year_cat[year][category] += float(row["TotalValue"])
        kg_by_year_cat[year][category] += float(row["TotalWeightKg"])
        by_destination[year][category]["EXIT_CLIENT_BILLING"] += float(row["TotalWeightKg"])

    cost_annual = {}
    for year, cat_values in value_by_year_cat.items():
        total_value = sum(cat_values.values())
        total_labor_overhead = labor_overhead_by_year.get(year, 0)
        cost_annual[year] = {}

        for category in CATEGORIES:
            billed_value = cat_values.get(category, 0)
            quantity_kg = kg_by_year_cat[year].get(category, 0)
            if quantity_kg == 0:
                continue

            allocation = allocate_category_cost(quantity_kg, billed_value, total_value, total_labor_overhead)
            rate_per_kg = allocation["rate_per_kg"]

            destinations = {}
            for exit_type, dest_kg in by_destination[year][category].items():
                destinations[exit_type] = round(dest_kg * rate_per_kg, 2)

            cost_annual[year][category] = {
                **allocation,
                "by_destination": destinations,
            }

    return cost_annual


def build_metrics(entries_monthly: dict, exits_monthly: dict) -> dict:
    metrics: dict = {}
    for year, months in entries_monthly.items():
        metrics.setdefault(year, {})
        for month, entry_types in months.items():
            total_entries = sum(sum(cats.values()) for cats in entry_types.values())
            metrics[year].setdefault(month, {})["total_entries_kg"] = round(total_entries, 2)

    for year, months in exits_monthly.items():
        metrics.setdefault(year, {})
        for month, exit_types in months.items():
            total_exits = sum(sum(cats.values()) for cats in exit_types.values())
            metrics[year].setdefault(month, {})["total_exits_kg"] = round(total_exits, 2)

    return metrics


def build_pending_summary() -> dict:
    def count(path):
        if not os.path.exists(path):
            return 0
        with open(path, newline="", encoding="utf-8") as f:
            return sum(1 for _ in csv.DictReader(f))

    return {
        "pending_items": count(os.path.join(MASTER_DIR, "items_pending.csv")),
        "pending_warehouses": count(os.path.join(MASTER_DIR, "warehouses_pending.csv")),
    }


def build_all_blocks() -> dict:
    entries_monthly, exits_monthly, entries_annual, exits_annual = build_entries_exits()
    return {
        "categories": CATEGORIES,
        "entriesMonthly": entries_monthly,
        "exitsMonthly": exits_monthly,
        "entriesAnnual": entries_annual,
        "exitsAnnual": exits_annual,
        "costAnnual": build_cost_allocation(exits_annual),
        "metrics": build_metrics(entries_monthly, exits_monthly),
        "pendingSummary": build_pending_summary(),
    }


if __name__ == "__main__":
    import json

    blocks = build_all_blocks()
    print(json.dumps(blocks, indent=2)[:2000])
