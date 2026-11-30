"""Automatically re-check every row of metrics.csv against the PDF page it cites.

For each row it opens the cited page and checks:
  1. the page is the consolidated table ("Consolidated" appears on the page)
  2. the metric's row exists (e.g. "Revenue from operations")
  3. the number on that row, in the right column, equals the value in the CSV
     (column 1 = current year FY2025-26, column 2 = previous year FY2024-25)

Run:  python chart/verify_metrics.py      (exit code 1 if any row fails)
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
YEAR_COLUMN = {"FY2025-26": 0, "FY2024-25": 1}   # position of the year in the table row
NUMBER = re.compile(r"^\(?\d{1,3}(,\d{2,3})+\)?$|^\d{4,}$")


def row_numbers(page, label):
    """Return the numbers printed on the same line as `label`, left to right."""
    words = page.get_text("words")                       # (x0, y0, x1, y1, word, ...)
    hits = page.search_for(label)
    if not hits:
        return None
    y_mid = (hits[0].y0 + hits[0].y1) / 2
    x_end = hits[0].x1
    same_line = [w for w in words if w[1] - 3 <= y_mid <= w[3] + 3 and w[0] > x_end]
    nums = [w[4] for w in sorted(same_line, key=lambda w: w[0]) if NUMBER.match(w[4])]
    values = [int(n.strip("()").replace(",", "")) for n in nums]
    # drop small note references like "12" or "2.18" that sit before the amounts
    return [v for v in values if v >= 1000]


def verify(row):
    page = pymupdf.open(ROOT / "data" / "raw" / row["report"])[int(row["page"]) - 1]
    text = page.get_text()
    nums = row_numbers(page, row["metric"])
    col = YEAR_COLUMN.get(row["fiscal_year"])
    found = nums[col] if nums and col is not None and len(nums) > col else None
    checks = {
        "consolidated page": "Consolidated" in text,
        "metric row found": nums is not None,
        "value in right column": found == int(row["value"]),
    }
    return checks, found


if __name__ == "__main__":
    df = pd.read_csv(ROOT / "chart" / "metrics.csv")
    failures = 0
    for _, r in df.iterrows():
        checks, found = verify(r)
        ok = all(checks.values())
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {r['company']:8} {r['fiscal_year']}  "
              f"csv={int(r['value']):>8,}  pdf={found if found is None else f'{found:,}':>8}  "
              f"p.{r['page']}" + ("" if ok else f"  {checks}"))
    print(f"\n{len(df) - failures}/{len(df)} values verified against the PDF.")
    sys.exit(1 if failures else 0)
