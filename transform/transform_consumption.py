"""Transforms raw/consumption.csv (Central -> external client billing) into
a clean table. No warehouse to classify here (always Central), only the item.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from classify import Classifier  # noqa: E402

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
RAW_PATH = os.path.join(BASE_DIR, "data", "raw", "consumption.csv")
ITEMS_CLASSIFIED = os.path.join(BASE_DIR, "data", "master", "items_classified.csv")
ITEMS_PENDING = os.path.join(BASE_DIR, "data", "master", "items_pending.csv")
OUT_PATH = os.path.join(BASE_DIR, "data", "transformed", "consumption_clean.csv")

FIELDNAMES = [
    "ConsumptionID", "ItemCode", "Category", "Client", "Quantity",
    "TotalWeightKg", "TotalValue", "Date", "Classified",
]


def transform() -> dict:
    item_clf = Classifier(ITEMS_CLASSIFIED, ITEMS_PENDING, "ItemCode", ["Category", "UnitWeightKg"])

    clean_rows = []
    with open(RAW_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            item = item_clf.classify(row["ItemCode"])
            quantity = int(row["Quantity"])
            unit_value = float(row["UnitValue"])
            unit_weight = float(item["UnitWeightKg"]) if item else 0.0

            clean_rows.append(
                {
                    "ConsumptionID": row["ConsumptionID"],
                    "ItemCode": row["ItemCode"],
                    "Category": item["Category"] if item else "",
                    "Client": row["Client"],
                    "Quantity": quantity,
                    "TotalWeightKg": round(quantity * unit_weight, 2),
                    "TotalValue": round(quantity * unit_value, 2),
                    "Date": row["Date"],
                    "Classified": item is not None,
                }
            )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(clean_rows)

    new_items = item_clf.save_pending()
    return {"rows": len(clean_rows), "new_pending_items": new_items}


if __name__ == "__main__":
    result = transform()
    print(f"Consumption: {result['rows']} rows -> {OUT_PATH}")
    print(f"New pending items discovered: {result['new_pending_items']}")
