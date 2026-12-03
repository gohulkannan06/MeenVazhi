"""Step 08: download dated, geo-referenced fish records around each location.

Sources:
  OBIS  https://api.obis.org/v3/occurrence  (Actinopteri AphiaID 10194, Elasmobranchii 10193)
  GBIF  https://api.gbif.org/v1/occurrence/search  (Elasmobranchii key 121 + every fish ORDER
        that contains a seed species; GBIF's backbone has no class for bony fishes, and querying
        all of Chordata pulls in hundreds of thousands of bird records)

Output: data/interim/occ_points.csv  (one row per record, both sources, not yet deduplicated)
Run:    python -m pipeline.occurrences_fetch
"""
from __future__ import annotations

import time

import requests

from pipeline.common import HTTP_HEADERS, INTERIM, MANUAL, RAW, circle_wkt, locations, read_csv, write_csv

OBIS_URL = "https://api.obis.org/v3/occurrence"
GBIF_URL = "https://api.gbif.org/v1/occurrence/search"
FIELDS = ["source", "record_id", "dataset", "scientific_name", "species", "aphia_id",
          "event_date", "year", "month", "lat", "lon", "uncertainty_m", "basis",
          "licence", "query_location"]


def fetch_obis(slug: str, wkt: str) -> list[dict]:
    rows, after = [], None
    while True:
        params = {"geometry": wkt, "taxonid": "10194,10193", "size": 5000}
        if after:
            params["after"] = after
        res = requests.get(OBIS_URL, params=params, headers=HTTP_HEADERS, timeout=120)
        res.raise_for_status()
        batch = res.json().get("results", [])
        if not batch:
            break
        for r in batch:
            rows.append({
                "source": "OBIS",
                "record_id": r.get("id"),
                "dataset": r.get("dataset_id"),
                "scientific_name": r.get("scientificName"),
                "species": r.get("species"),
                "aphia_id": r.get("speciesid") or r.get("aphiaID"),
                "event_date": r.get("eventDate"),
                "year": r.get("date_year"),
                "month": r.get("month"),
                "lat": r.get("decimalLatitude"),
                "lon": r.get("decimalLongitude"),
                "uncertainty_m": r.get("coordinateUncertaintyInMeters"),
                "basis": r.get("basisOfRecord"),
                "licence": r.get("license"),
                "query_location": slug,
            })
        after = batch[-1]["id"]
        if len(batch) < 5000:
            break
        time.sleep(0.5)
    return rows


def gbif_fish_taxon_keys() -> list[int]:
    """Elasmobranchii + the GBIF order key of every seed species (bony-fish orders)."""
    keys = {121}
    for s in read_csv(MANUAL / "species_seed.csv"):
        j = requests.get("https://api.gbif.org/v1/species/match", params={"name": s["scientific_name"]},
                         headers=HTTP_HEADERS, timeout=60).json()
        if j.get("orderKey") and j.get("phylumKey") == 44:
            keys.add(j["orderKey"])
    return sorted(keys)


def fetch_gbif(slug: str, wkt: str, taxon_keys: list[int]) -> list[dict]:
    rows, offset = [], 0
    while True:
        params = {"geometry": wkt, "taxonKey": taxon_keys, "hasCoordinate": "true",
                  "hasGeospatialIssue": "false", "occurrenceStatus": "PRESENT",
                  "limit": 300, "offset": offset}
        res = requests.get(GBIF_URL, params=params, headers=HTTP_HEADERS, timeout=120)
        res.raise_for_status()
        data = res.json()
        for r in data.get("results", []):
            rows.append({
                "source": "GBIF",
                "record_id": r.get("key"),
                "dataset": r.get("datasetKey"),
                "scientific_name": r.get("scientificName"),
                "species": r.get("species"),
                "aphia_id": "",
                "event_date": r.get("eventDate"),
                "year": r.get("year"),
                "month": r.get("month"),
                "lat": r.get("decimalLatitude"),
                "lon": r.get("decimalLongitude"),
                "uncertainty_m": r.get("coordinateUncertaintyInMeters"),
                "basis": r.get("basisOfRecord"),
                "licence": r.get("license"),
                "query_location": slug,
            })
        offset += 300
        if data.get("endOfRecords", True) or offset >= 100_000:
            break
        time.sleep(0.3)
    return rows


def cached(path, fetch):
    """Per-location raw cache in data/raw/occ/ so an interrupted run resumes where it stopped."""
    if path.exists():
        return read_csv(path)
    rows = fetch()
    write_csv(path, rows, FIELDS)
    return rows


def main() -> None:
    cache_dir = RAW / "occ"
    cache_dir.mkdir(parents=True, exist_ok=True)
    taxon_keys = gbif_fish_taxon_keys()
    print(f"GBIF fish taxon keys ({len(taxon_keys)}): {taxon_keys}", flush=True)
    all_rows: list[dict] = []
    for loc in locations():
        wkt = circle_wkt(float(loc["latitude"]), float(loc["longitude"]), float(loc["radius_km"]))
        obis = cached(cache_dir / f"{loc['slug']}_obis.csv", lambda: fetch_obis(loc["slug"], wkt))
        gbif = cached(cache_dir / f"{loc['slug']}_gbif.csv", lambda: fetch_gbif(loc["slug"], wkt, taxon_keys))
        print(f"{loc['slug']:22s} OBIS={len(obis):5d}  GBIF={len(gbif):5d}", flush=True)
        all_rows += obis + gbif
    out = INTERIM / "occ_points.csv"
    write_csv(out, all_rows, FIELDS)
    print(f"wrote {len(all_rows)} raw records -> {out}")


if __name__ == "__main__":
    main()
