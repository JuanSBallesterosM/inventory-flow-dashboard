"""Seeded synthetic data generator for the inventory flow pipeline.

Simulates raw exports from an ERP-like system: inter-warehouse transfers,
vendor purchases, and client consumption/billing records — plus a master
classification catalog for items and warehouses. A handful of item/warehouse
codes are deliberately left OUT of the "classified" master lists (but do
appear in the raw exports), so the classification step genuinely discovers
and flags them as pending, rather than the pending list being pre-baked.
"""

import csv
import os
import random
from datetime import datetime, timedelta

SEED = 11
NUM_DAYS = 365
BASE_DIR = os.path.dirname(__file__)
RAW_DIR = os.path.join(BASE_DIR, "raw")
MASTER_DIR = os.path.join(BASE_DIR, "master")

CATEGORIES = ["MECHANICAL", "ELECTRICAL", "HYDRAULIC", "INSTRUMENTATION"]

# Warehouse types:
#   CENTRAL           - the plant/hub being reported on
#   REGIONAL_A/B      - upstream warehouses that transfer stock INTO Central
#   SITE_A/B          - downstream warehouses that receive stock OUT of Central
#   INTERNAL          - internal consumption point (excluded from cost billing)
WAREHOUSE_TYPES = ["REGIONAL_A", "REGIONAL_B", "SITE_A", "SITE_B", "INTERNAL"]

NUM_CLASSIFIED_ITEMS = 60
NUM_PENDING_ITEMS = 6
NUM_CLASSIFIED_WAREHOUSES = 10
NUM_PENDING_WAREHOUSES = 2

NUM_TRANSFERS = 2200
NUM_PURCHASES = 900
NUM_CONSUMPTION = 700


def _write_csv(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_master_catalog(rng: random.Random):
    classified_items = []
    for i in range(1, NUM_CLASSIFIED_ITEMS + 1):
        classified_items.append(
            {
                "ItemCode": f"ITM-{i:04d}",
                "Category": rng.choice(CATEGORIES),
                "UnitWeightKg": round(rng.uniform(0.2, 25.0), 2),
            }
        )

    pending_items = [
        {"ItemCode": f"ITM-{i:04d}"}
        for i in range(
            NUM_CLASSIFIED_ITEMS + 1, NUM_CLASSIFIED_ITEMS + NUM_PENDING_ITEMS + 1
        )
    ]

    classified_warehouses = [
        {"WarehouseCode": "WH-CENTRAL", "WarehouseType": "CENTRAL"}
    ]
    for i in range(1, NUM_CLASSIFIED_WAREHOUSES + 1):
        classified_warehouses.append(
            {
                "WarehouseCode": f"WH-{i:03d}",
                "WarehouseType": rng.choice(WAREHOUSE_TYPES),
            }
        )

    pending_warehouses = [
        {"WarehouseCode": f"WH-{i:03d}"}
        for i in range(
            NUM_CLASSIFIED_WAREHOUSES + 1,
            NUM_CLASSIFIED_WAREHOUSES + NUM_PENDING_WAREHOUSES + 1,
        )
    ]

    return classified_items, pending_items, classified_warehouses, pending_warehouses


def _all_item_codes(classified_items, pending_items) -> list[str]:
    return [i["ItemCode"] for i in classified_items] + [i["ItemCode"] for i in pending_items]


def _warehouses_by_type(classified_warehouses, pending_warehouses, wh_type) -> list[str]:
    codes = [w["WarehouseCode"] for w in classified_warehouses if w["WarehouseType"] == wh_type]
    # Pending warehouses have no known type — but they DO show up in raw
    # exports (that's the whole point), attached to a random real movement.
    codes += [w["WarehouseCode"] for w in pending_warehouses]
    return codes


def build_transfers(rng: random.Random, item_codes, classified_wh, pending_wh, start_date):
    upstream = _warehouses_by_type(classified_wh, pending_wh, "REGIONAL_A") + _warehouses_by_type(
        classified_wh, [], "REGIONAL_B"
    )
    downstream = (
        _warehouses_by_type(classified_wh, [], "SITE_A")
        + _warehouses_by_type(classified_wh, [], "SITE_B")
        + _warehouses_by_type(classified_wh, [], "INTERNAL")
        + _warehouses_by_type(classified_wh, pending_wh, "SITE_A")
    )

    rows = []
    for i in range(1, NUM_TRANSFERS + 1):
        date = start_date + timedelta(days=rng.randint(0, NUM_DAYS - 1))
        # Roughly half inbound (upstream -> central), half outbound (central -> downstream)
        if rng.random() < 0.5:
            from_wh, to_wh = rng.choice(upstream), "WH-CENTRAL"
        else:
            from_wh, to_wh = "WH-CENTRAL", rng.choice(downstream)

        quantity = rng.randint(5, 500)
        rows.append(
            {
                "TransferID": f"TRF-{i:05d}",
                "ItemCode": rng.choice(item_codes),
                "FromWarehouse": from_wh,
                "ToWarehouse": to_wh,
                "Quantity": quantity,
                "UnitValue": round(rng.uniform(2.0, 80.0), 2),
                "Date": date.strftime("%Y-%m-%d"),
            }
        )
    return rows


def build_purchases(rng: random.Random, item_codes, start_date):
    rows = []
    for i in range(1, NUM_PURCHASES + 1):
        date = start_date + timedelta(days=rng.randint(0, NUM_DAYS - 1))
        rows.append(
            {
                "PurchaseID": f"PUR-{i:05d}",
                "ItemCode": rng.choice(item_codes),
                "Warehouse": "WH-CENTRAL",
                "Quantity": rng.randint(10, 800),
                "UnitValue": round(rng.uniform(2.0, 80.0), 2),
                "Date": date.strftime("%Y-%m-%d"),
            }
        )
    return rows


def build_consumption(rng: random.Random, item_codes, start_date):
    clients = [f"CLIENT-{c}" for c in "ABCDEFG"]
    rows = []
    for i in range(1, NUM_CONSUMPTION + 1):
        date = start_date + timedelta(days=rng.randint(0, NUM_DAYS - 1))
        rows.append(
            {
                "ConsumptionID": f"CON-{i:05d}",
                "ItemCode": rng.choice(item_codes),
                "Client": rng.choice(clients),
                "Quantity": rng.randint(1, 200),
                "UnitValue": round(rng.uniform(2.0, 80.0), 2),
                "Date": date.strftime("%Y-%m-%d"),
            }
        )
    return rows


def generate() -> None:
    rng = random.Random(SEED)
    start_date = datetime(2025, 1, 1)

    classified_items, pending_items, classified_wh, pending_wh = build_master_catalog(rng)
    item_codes = _all_item_codes(classified_items, pending_items)

    transfers = build_transfers(rng, item_codes, classified_wh, pending_wh, start_date)
    purchases = build_purchases(rng, item_codes, start_date)
    consumption = build_consumption(rng, item_codes, start_date)

    _write_csv(
        os.path.join(MASTER_DIR, "items_classified.csv"),
        ["ItemCode", "Category", "UnitWeightKg"],
        classified_items,
    )
    _write_csv(
        os.path.join(MASTER_DIR, "warehouses_classified.csv"),
        ["WarehouseCode", "WarehouseType"],
        classified_wh,
    )
    _write_csv(os.path.join(RAW_DIR, "transfers.csv"), list(transfers[0].keys()), transfers)
    _write_csv(os.path.join(RAW_DIR, "purchases.csv"), list(purchases[0].keys()), purchases)
    _write_csv(os.path.join(RAW_DIR, "consumption.csv"), list(consumption[0].keys()), consumption)

    cost_base = []
    for year in (2025, 2026):
        for month in range(1, 13):
            cost_base.append(
                {
                    "Year": year,
                    "Month": month,
                    "Labor": round(rng.uniform(18000, 26000), 2),
                    "Overhead": round(rng.uniform(9000, 15000), 2),
                }
            )
    _write_csv(os.path.join(MASTER_DIR, "cost_base.csv"), ["Year", "Month", "Labor", "Overhead"], cost_base)

    category_rates = [
        {"Category": cat, "ReferenceRatePerKg": round(rng.uniform(3.0, 12.0), 2)}
        for cat in CATEGORIES
    ]
    _write_csv(
        os.path.join(MASTER_DIR, "category_rates.csv"),
        ["Category", "ReferenceRatePerKg"],
        category_rates,
    )

    print(f"Generated {len(transfers)} transfers, {len(purchases)} purchases, "
          f"{len(consumption)} consumption records.")
    print(f"Master catalog: {len(classified_items)} classified items "
          f"({NUM_PENDING_ITEMS} intentionally left unclassified), "
          f"{len(classified_wh)} classified warehouses "
          f"({NUM_PENDING_WAREHOUSES} intentionally left unclassified).")


if __name__ == "__main__":
    generate()
