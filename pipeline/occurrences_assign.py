"""Step 09: turn raw OBIS/GBIF points into location x month evidence rows.

Input:  data/interim/occ_points.csv, data/interim/name_map.csv, data/manual/locations.csv
Output: data/processed/occurrences_obis_gbif.csv
        data/processed/occurrence_coverage.csv   (records per location x month, for QA)

Rules:
- Name must map (via WoRMS) to an accepted fish species in species.csv.
- Point is assigned to EVERY location whose radius contains it (neighbouring places share records).
- Records without a month are dropped (they cannot answer "which month").
- Duplicates across OBIS/GBIF are removed on (species, date, lat/lon rounded to 0.01 deg).
- Aggregated to (species, location, month, year, source); confidence "medium", or "low"
  when coordinate uncertainty > 10 km.

Run: python -m pipeline.occurrences_assign
"""
from __future__ import annotations

import collections

from pipeline.common import INTERIM, PROCESSED, haversine_km, locations, read_csv, write_csv

SOURCE_CODES = {"OBIS": "OBIS_API", "GBIF": "GBIF_API"}


def to_int(value) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def main() -> None:
    locs = [{**l, "lat": float(l["latitude"]), "lon": float(l["longitude"]), "r": float(l["radius_km"])}
            for l in locations()]
    name_map = {r["input_name"]: r["accepted_name"] for r in read_csv(INTERIM / "name_map.csv")}
    accepted = {r["scientific_name"] for r in read_csv(PROCESSED / "species.csv")}

    seen, dropped = set(), collections.Counter()
    agg: dict[tuple, dict] = {}
    raw = read_csv(INTERIM / "occ_points.csv")
    for r in raw:
        name = name_map.get((r["species"] or "").strip())
        if not name or name not in accepted:
            dropped["not an accepted fish species"] += 1
            continue
        month, year = to_int(r["month"]), to_int(r["year"])
        if not month or not 1 <= month <= 12:
            dropped["no month"] += 1
            continue
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except ValueError:
            dropped["bad coordinates"] += 1
            continue
        key = (name, (r["event_date"] or "")[:10], round(lat, 2), round(lon, 2))
        if key in seen:
            dropped["duplicate (OBIS/GBIF overlap)"] += 1
            continue
        seen.add(key)

        # every location whose radius contains the point: neighbouring landing places share records
        near = [l for l in locs if haversine_km(lat, lon, l["lat"], l["lon"]) <= l["r"]]
        if not near:
            dropped["outside radius"] += 1
            continue
        uncertainty = to_int(r["uncertainty_m"]) or 0
        conf = "low" if uncertainty > 10_000 else "medium"
        for loc in near:
            k = (name, loc["slug"], month, year, r["source"])
            row = agg.setdefault(k, {
                "scientific_name": name, "location_slug": loc["slug"], "month": month,
                "year": year or "", "evidence_type": "occurrence_record", "confidence": conf,
                "source_code": SOURCE_CODES[r["source"]], "record_count": 0, "external_ref": r["record_id"],
            })
            row["record_count"] += 1
            if conf == "medium":
                row["confidence"] = "medium"

    rows = sorted(agg.values(), key=lambda x: (x["location_slug"], x["month"], x["scientific_name"]))
    write_csv(PROCESSED / "occurrences_obis_gbif.csv", rows)

    cov = collections.defaultdict(set)
    for x in rows:
        cov[(x["location_slug"], x["month"])].add(x["scientific_name"])
    coverage = []
    for l in locs:
        months = {m: len(cov.get((l["slug"], m), ())) for m in range(1, 13)}
        coverage.append({"location": l["slug"], **{f"m{m:02d}": months[m] for m in range(1, 13)},
                         "months_covered": sum(1 for v in months.values() if v)})
    write_csv(PROCESSED / "occurrence_coverage.csv", coverage)

    print(f"raw records: {len(raw)}  kept: {len(seen) - sum(v for k, v in dropped.items() if k == 'outside radius')}")
    for reason, n in dropped.most_common():
        print(f"  dropped {n:6d}  {reason}")
    print(f"evidence rows: {len(rows)}  species: {len({x['scientific_name'] for x in rows})}")
    print("species per month (location: Jan..Dec | months covered)")
    for c in coverage:
        print(f"  {c['location']:22s} " + " ".join(f"{c[f'm{m:02d}']:3d}" for m in range(1, 13))
              + f" | {c['months_covered']}/12")


if __name__ == "__main__":
    main()
