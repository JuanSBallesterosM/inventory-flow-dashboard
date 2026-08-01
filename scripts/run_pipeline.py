"""Runs the full pipeline end-to-end, one step at a time, mirroring the
real system's "one script per source, run in order, stop on failure" shape
— just as one Python entry point instead of a .bat file.
"""

import os
import shutil
import sys

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(BASE_DIR, "data"))
sys.path.insert(0, os.path.join(BASE_DIR, "transform"))
sys.path.insert(0, os.path.join(BASE_DIR, "aggregate"))
sys.path.insert(0, os.path.join(BASE_DIR, "dashboard"))


def main() -> None:
    print("1/6 Generating synthetic raw sources + master catalog...")
    import generate_sources
    generate_sources.generate()

    print("\n2/6 Transforming transfers...")
    import transform_transfers
    print(transform_transfers.transform())

    print("\n3/6 Transforming purchases...")
    import transform_purchases
    print(transform_purchases.transform())

    print("\n4/6 Transforming consumption...")
    import transform_consumption
    print(transform_consumption.transform())

    print("\n5/6 Aggregating + merging into docs/data.js...")
    import build_blocks
    import merge_data_js
    blocks = build_blocks.build_all_blocks()
    js_blocks = {
        "ENTRIES_MONTHLY": blocks["entriesMonthly"],
        "EXITS_MONTHLY": blocks["exitsMonthly"],
        "ENTRIES_ANNUAL": blocks["entriesAnnual"],
        "EXITS_ANNUAL": blocks["exitsAnnual"],
        "COST_ANNUAL": blocks["costAnnual"],
        "METRICS": blocks["metrics"],
        "PENDING_SUMMARY": blocks["pendingSummary"],
    }
    result = merge_data_js.merge_into_file(js_blocks)
    print(f"   inserted={result['inserted']} replaced={result['replaced']} braces={result['braces_after']}")

    print("\n6/6 Copying dashboard template + generating standalone share file...")
    docs_dir = os.path.join(BASE_DIR, "docs")
    os.makedirs(docs_dir, exist_ok=True)
    shutil.copyfile(
        os.path.join(BASE_DIR, "dashboard", "template.html"),
        os.path.join(docs_dir, "index.html"),
    )
    import generate_standalone
    generate_standalone.generate()

    print("\nDone. Open docs/index.html in a browser.")


if __name__ == "__main__":
    main()
