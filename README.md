# Multi-Warehouse Inventory Flow Dashboard

[![Tests](https://github.com/JuanSBallesterosM/inventory-flow-dashboard/actions/workflows/test.yml/badge.svg)](https://github.com/JuanSBallesterosM/inventory-flow-dashboard/actions/workflows/test.yml)

An ETL pipeline that turns raw ERP-style exports into an auto-updating,
self-contained dashboard tracking spare-parts flow, cost allocation, and
monthly metrics across a multi-warehouse network — no BI license, no server.

**Live demo:** https://juansballesterosm.github.io/inventory-flow-dashboard/

> Inspired by a real internal automation I built at my job (replacing manual
> Excel pivot-table work with an auto-updating HTML dashboard fed from our
> ERP). This repo is a full rebuild from scratch: different domain
> (spare-parts logistics instead of the original industry), 100% synthetic
> data, and no real company names, figures, or business rules — the original
> involves confidential employer data. What's kept is the underlying
> engineering pattern, which is generic.

## Problem

Inventory flow across multiple warehouses (regional sources, a central hub,
downstream sites, external billing) is often reported by manually rebuilding
pivot tables from fresh ERP exports every period — slow, error-prone, and it
throws away the previous version's version history. New item/warehouse codes
that show up in an export but aren't yet catalogued get silently dropped or
guessed instead of flagged for review.

## Approach

1. **Independent per-source transforms** (`transform/`) — inter-warehouse
   transfers, vendor purchases, and client billing records are each cleaned
   separately, classified against a shared master catalog (`data/master/`).
2. **Genuine pending-classification discovery** (`transform/classify.py`) —
   any item or warehouse code seen in a raw export that isn't in the
   classified master list gets flagged as pending, not dropped or guessed.
3. **Aggregation** (`aggregate/build_blocks.py`) computes monthly/annual
   entries and exits by category, and allocates shared labor+overhead cost
   across categories proportional to billed value.
4. **Safe partial merge** (`aggregate/merge_data_js.py`) — instead of
   regenerating the whole dashboard data file, only the specific named
   blocks this pipeline owns get replaced, found by brace-balance matching
   (not line numbers or a naive string replace), so unrelated hand-maintained
   blocks in the same file are never touched. Every write is preceded by a
   timestamped backup, and a brace-balance check runs before the write is
   considered safe.
5. **Multi-tab dashboard** (`dashboard/template.html`) — Flow / Costs /
   Metrics tabs with drill-down detail by category, Chart.js, no external
   data fetch (avoids `file://` CORS issues entirely).
6. **Standalone share file** (`dashboard/generate_standalone.py`) — inlines
   the data file into one dependency-free HTML for sharing without the
   `docs/` folder.

## Stack

Python (standard library only), HTML/CSS/JS, Chart.js.

## What I Learned

A safe partial-file merge needs brace-balance matching, not line numbers —
and needs to explicitly skip over string literals while counting braces, or
a brace that happens to appear inside quoted text breaks the match. When
inlining generated content into another file with a template replace, a
regex substitution with a plain string argument is dangerous if the content
being inserted might contain a literal backslash or `\1`-style sequence —
using a callback instead of a plain replacement string sidesteps that
entirely. Also (caught by an actual headless-browser screenshot, not just
"no console errors"): sorting a JS object's keys by insertion order instead
of an explicit calendar order will silently scramble a month-by-month chart.

## Business Value

Removes the recurring manual rebuild of a flow/cost report every period,
without losing new-code review along the way — the classification list
means a genuinely new item or warehouse gets flagged for someone to look at,
rather than silently miscounted or dropped.

## Quick Start

Requires Python 3.10+ (standard library only — no `pip install` needed).

**Windows (PowerShell):**

```powershell
.\scripts\build.ps1
```

**macOS / Linux:**

```bash
./scripts/build.sh
```

Then open `docs/index.html` in any browser (or `docs/standalone.html` for
the single-file version). Run the same command again to see the safe-merge
behavior: it replaces the existing blocks instead of duplicating them, and
a hand-authored block (`MANUAL_NOTES` in `docs/data.js`) is never touched.

## Testing

```powershell
.\scripts\test.ps1   # Windows
./scripts/test.sh    # macOS / Linux
```

Covers: classification (new vs. already-pending codes), the safe-merge
brace-balancing (including a brace inside a string literal, and that a
second merge replaces rather than duplicates), and the cost-allocation
formula against hand-computed expected values. Runs automatically on every
push via GitHub Actions (see badge above).

## Project Structure

```
data/generate_sources.py        # seeded synthetic raw exports + master catalog
transform/classify.py            # shared classification + pending-discovery logic
transform/transform_*.py         # one self-contained transform per source
aggregate/build_blocks.py        # entries/exits by category, cost allocation
aggregate/merge_data_js.py       # safe brace-balanced partial merge + backups
dashboard/template.html          # Flow / Costs / Metrics tabs, drill-down
dashboard/generate_standalone.py # inlines data.js into one shareable file
tests/                           # classify, merge, cost-allocation math
docs/                            # data.js, index.html, standalone.html — GitHub Pages source
scripts/                         # build.ps1/.sh (full pipeline), test.ps1/.sh
```
