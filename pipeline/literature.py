"""Step 08b: validate hand-entered literature, landing and field records.

Input  data/manual/literature_records.csv   (one row per species x location x month, typed from a paper,
                                              a CMFRI landing-centre report or a field visit)
Output data/processed/occurrences_literature.csv   (same layout as occurrences_obis_gbif.csv)

Columns of the input file:
  source_code      must exist in data/manual/sources.csv (add the paper there first)
  scientific_name  matched to the catalogue; the accepted WoRMS name or any known synonym/common name
  location_slug    one of data/manual/locations.csv
  month            1-12, or blank when the source only says "present at this place" (checklist)
  year             optional
  evidence_type    literature | landing_record | checklist | field_observation
  confidence       high | medium | low   (blank = medium)
  quantity_kg      optional, only when the source gives a catch figure
  page_ref         page / table / figure in the source, so anyone can check the row
  notes            optional

Rows that fail are listed with the reason and a name suggestion; nothing is written if any row fails,
unless --skip-bad is given.

Run: python -m pipeline.literature [--skip-bad]
"""
from __future__ import annotations

import sys

from rapidfuzz import fuzz, process

from pipeline.common import MANUAL, PROCESSED, read_csv, write_csv

INPUT = MANUAL / "literature_records.csv"
OUTPUT = PROCESSED / "occurrences_literature.csv"
COLUMNS = ["source_code", "scientific_name", "location_slug", "month", "year", "evidence_type",
           "confidence", "quantity_kg", "page_ref", "notes"]
EVIDENCE = {"literature", "landing_record", "checklist", "field_observation"}
CONFIDENCE = {"high", "medium", "low"}


def name_index() -> dict[str, str]:
    """Every name we know (lower-case) -> accepted scientific name in the catalogue."""
    idx = {}
    for r in read_csv(PROCESSED / "species.csv"):
        idx[r["scientific_name"].lower()] = r["scientific_name"]
    for path in (PROCESSED / "species_names_fishbase.csv",):
        if path.exists():
            for r in read_csv(path):
                idx.setdefault(r["name"].lower(), r["scientific_name"])
    for r in read_csv(MANUAL / "species_seed.csv"):
        sci = idx.get(r["scientific_name"].lower())
        if not sci:
            continue
        for col in ("english_name", "tamil_name", "tamil_latn"):
            if r.get(col):
                idx.setdefault(r[col].lower(), sci)
    return idx


def validate(rows: list[dict]) -> tuple[list[dict], list[str]]:
    sources = {r["code"] for r in read_csv(MANUAL / "sources.csv")}
    slugs = {r["slug"] for r in read_csv(MANUAL / "locations.csv")}
    names = name_index()
    good, errors = [], []
    for n, r in enumerate(rows, start=2):  # line 1 is the header
        r = {k: (r.get(k) or "").strip() for k in COLUMNS}
        why = []
        if r["source_code"] not in sources:
            why.append(f"source_code '{r['source_code']}' is not in sources.csv")
        if r["location_slug"] not in slugs:
            why.append(f"location_slug '{r['location_slug']}' unknown")
        sci = names.get(r["scientific_name"].lower())
        if not sci:
            hint = process.extractOne(r["scientific_name"].lower(), names.keys(), scorer=fuzz.WRatio)
            why.append(f"species '{r['scientific_name']}' not in catalogue"
                       + (f" (did you mean '{names[hint[0]]}'?)" if hint and hint[1] >= 80 else
                          " (add it to species_seed.csv and rerun species_worms)"))
        if r["month"] and not (r["month"].isdigit() and 1 <= int(r["month"]) <= 12):
            why.append(f"month '{r['month']}' must be 1-12 or blank")
        if r["year"] and not (r["year"].isdigit() and 1900 <= int(r["year"]) <= 2100):
            why.append(f"year '{r['year']}' looks wrong")
        ev = r["evidence_type"] or ("literature" if r["month"] else "checklist")
        if ev not in EVIDENCE:
            why.append(f"evidence_type '{ev}' must be one of {', '.join(sorted(EVIDENCE))}")
        if ev != "checklist" and not r["month"]:
            why.append("month is required unless evidence_type is checklist")
        conf = r["confidence"] or "medium"
        if conf not in CONFIDENCE:
            why.append(f"confidence '{conf}' must be high, medium or low")
        if not r["page_ref"]:
            why.append("page_ref is required so the row can be checked against the source")
        if why:
            errors.append(f"line {n}: " + "; ".join(why))
            continue
        good.append({
            "scientific_name": sci, "location_slug": r["location_slug"], "month": r["month"],
            "year": r["year"], "evidence_type": ev, "confidence": conf, "source_code": r["source_code"],
            "record_count": 1, "external_ref": r["page_ref"][:120], "quantity_kg": r["quantity_kg"],
            "notes": r["notes"][:500],
        })
    return good, errors


def main() -> None:
    if not INPUT.exists():
        write_csv(INPUT, [], fieldnames=COLUMNS)
        print(f"created empty template {INPUT.name}; fill it in and run again")
        return
    rows = read_csv(INPUT)
    good, errors = validate(rows)
    for e in errors:
        print("  ", e)
    if errors and "--skip-bad" not in sys.argv:
        print(f"{len(errors)} of {len(rows)} rows have problems; nothing written (use --skip-bad to "
              f"write the {len(good)} good rows)")
        sys.exit(1)
    write_csv(OUTPUT, good, fieldnames=["scientific_name", "location_slug", "month", "year", "evidence_type",
                                        "confidence", "source_code", "record_count", "external_ref",
                                        "quantity_kg", "notes"])
    print(f"literature records: {len(good)} written, {len(errors)} skipped -> {OUTPUT.name}")


if __name__ == "__main__":
    main()
