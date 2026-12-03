"""Step 02: convert hand-keyed CMFRI landing tables into long-format rows.

Inputs (data/manual):
  cmfri_landings_keyed.csv  wide table: group, TN_2013, ..., PY_2015, plus a TOTAL row
  cmfri_resource_groups.csv the 83 CMFRI resource groups
  mfis265_annual.csv        state totals 2010-2024 (lakh tonnes)

Output (data/processed):
  state_landings.csv        state, year, resource_group, landings_tonnes, source_code

Run:  python -I pipeline/cmfri_tables.py
Blank cells mean "not listed in that year's table" and are skipped; they are never stored as 0.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "data" / "manual"
PROCESSED = ROOT / "data" / "processed"

STATE_CODES = {"TN": "Tamil Nadu", "PY": "Puducherry"}
# CMFRI's published totals differ from the sum of rows by a few tonnes (rounding).
TOTAL_TOLERANCE_T = 5


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def source_code(state_code: str, year: str) -> str:
    return f"CMFRI_{state_code}_{year}"


def build_rows() -> list[dict]:
    groups = {g["name"] for g in read_csv(MANUAL / "cmfri_resource_groups.csv")}
    keyed = read_csv(MANUAL / "cmfri_landings_keyed.csv")
    columns = [c for c in keyed[0] if c != "group"]

    totals = next(r for r in keyed if r["group"] == "TOTAL")
    rows: list[dict] = []
    errors: list[str] = []

    for col in columns:
        state_code, year = col.split("_")
        col_sum = 0
        for r in keyed:
            if r["group"] == "TOTAL":
                continue
            if r["group"] not in groups:
                errors.append(f"unknown resource group: {r['group']!r}")
                continue
            value = r[col].strip()
            if not value:
                continue
            tonnes = int(value)
            col_sum += tonnes
            rows.append({
                "state": STATE_CODES[state_code],
                "year": year,
                "quarter": "",
                "resource_group": r["group"],
                "landings_tonnes": tonnes,
                "source_code": source_code(state_code, year),
            })
        printed = int(totals[col])
        diff = col_sum - printed
        status = "OK" if abs(diff) <= TOTAL_TOLERANCE_T else "FAIL"
        print(f"{col}: sum={col_sum} printed={printed} diff={diff:+d} {status}")
        if status == "FAIL":
            errors.append(f"{col} total mismatch ({diff:+d} t)")
        rows.append({
            "state": STATE_CODES[state_code], "year": year, "quarter": "",
            "resource_group": "", "landings_tonnes": printed,
            "source_code": source_code(state_code, year),
        })

    for r in read_csv(MANUAL / "mfis265_annual.csv"):
        rows.append({
            "state": r["state"], "year": r["year"], "quarter": "",
            "resource_group": "",
            "landings_tonnes": round(float(r["landings_lakh_tonnes"]) * 100_000),
            "source_code": r["source_code"],
        })

    if errors:
        sys.exit("QA failed:\n  " + "\n  ".join(errors))
    return rows


def main() -> None:
    rows = build_rows()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    out = PROCESSED / "state_landings.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
