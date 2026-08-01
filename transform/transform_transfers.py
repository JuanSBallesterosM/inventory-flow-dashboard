"""Transforms raw/transfers.csv into a clean table: resolves each transfer's
item category and both warehouses' types, computes total weight/value.
Self-contained: only touches transfers.csv and the master catalog.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from classify import Classifier  # noqa: E402

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
RAW_PATH = os.path.join(BASE_DIR, "data", "raw", "transfers.csv")
ITEMS_CLASSIFIED = os.path.join(BASE_DIR, "data", "master", "items_classified.csv")
ITEMS_PENDING = os.path.join(BASE_DIR, "data", "master", "items_pending.csv")
WAREHOUSES_CLASSIFIED = os.path.join(BASE_DIR, "data", "master", "warehouses_classified.csv")
WAREHOUSES_PENDING = os.path.join(BASE_DIR, "data", "master", "warehouses_pending.csv")
OUT_PATH = os.path.join(BASE_DIR, "data", "transformed", "transfers_clean.csv")

FIELDNAMES = [
    "TransferID", "ItemCode", "Category", "FromWarehouse", "FromType",
    "ToWarehouse", "ToType", "Quantity", "TotalWeightKg", "TotalValue",
    "Date", "Classified",
]


def transform() -> dict:
    item_clf = Classifier(ITEMS_CLASSIFIED, ITEMS_PENDING, "ItemCode", ["Category", "UnitWeightKg"])
    wh_clf = Classifier(WAREHOUSES_CLASSIFIED, WAREHOUSES_PENDING, "WarehouseCode", ["WarehouseType"])

    clean_rows = []
    with open(RAW_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            item = item_clf.classify(row["ItemCode"])
            from_wh = wh_clf.classify(row["FromWarehouse"])
            to_wh = wh_clf.classify(row["ToWarehouse"])
            quantity = int(row["Quantity"])
            unit_value = float(row["UnitValue"])

            classified = item is not None and from_wh is not None and to_wh is not None
            unit_weight = float(item["UnitWeightKg"]) if item else 0.0

            clean_rows.append(
                {
                    "TransferID": row["TransferID"],
                    "ItemCode": row["ItemCode"],
                    "Category": item["Category"] if item else "",
                    "FromWarehouse": row["FromWarehouse"],
                    "FromType": from_wh["WarehouseType"] if from_wh else "",
                    "ToWarehouse": row["ToWarehouse"],
                    "ToType": to_wh["WarehouseType"] if to_wh else "",
                    "Quantity": quantity,
                    "TotalWeightKg": round(quantity * unit_weight, 2),
                    "TotalValue": round(quantity * unit_value, 2),
                    "Date": row["Date"],
                    "Classified": classified,
                }
            )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(clean_rows)

    new_items = item_clf.save_pending()
    new_warehouses = wh_clf.save_pending()

    return {"rows": len(clean_rows), "new_pending_items": new_items, "new_pending_warehouses": new_warehouses}


if __name__ == "__main__":
    result = transform()
    print(f"Transfers: {result['rows']} rows -> {OUT_PATH}")
    print(f"New pending items discovered: {result['new_pending_items']}")
    print(f"New pending warehouses discovered: {result['new_pending_warehouses']}")
