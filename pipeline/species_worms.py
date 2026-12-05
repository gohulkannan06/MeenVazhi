"""Steps 05-06: build the species list and normalise every name with WoRMS.

Inputs:  data/manual/species_seed.csv     hand-picked commercial species (CMFRI groups)
         data/interim/occ_points.csv       species names from OBIS/GBIF records
Output:  data/processed/species.csv        one row per accepted fish species
         data/interim/name_map.csv         every input name -> accepted name / AphiaID
         data/interim/unmatched_names.csv  names WoRMS could not match (manual review)

Rules:
- Only names WoRMS resolves to an *accepted* marine-capable species are kept.
- Classes kept: Teleostei/Actinopteri, Elasmobranchii, Holocephali (true fishes).
- Seed species are always kept; occurrence-only species need >= MIN_RECORDS records.

Run: python -m pipeline.species_worms
"""
from __future__ import annotations

import collections
import json
import time

import requests

from pipeline.common import HTTP_HEADERS, INTERIM, MANUAL, PROCESSED, read_csv, write_csv

WORMS = "https://www.marinespecies.org/rest"
# WoRMS currently files bony fishes under class "Teleostei" (older records: "Actinopteri").
FISH_CLASSES = {"Teleostei", "Actinopteri", "Elasmobranchii", "Holocephali"}
MIN_RECORDS = 2
CACHE = INTERIM / "worms_cache.json"
INTERIM.mkdir(parents=True, exist_ok=True)


def load_cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def get(url: str, tries: int = 5, **kwargs) -> requests.Response:
    """WoRMS is sometimes slow: wait and retry instead of losing the run."""
    for attempt in range(1, tries + 1):
        try:
            res = requests.get(url, headers=HTTP_HEADERS, timeout=180, **kwargs)
            if res.status_code < 500:
                return res
        except (requests.ConnectionError, requests.Timeout):
            if attempt == tries:
                raise
        print(f"  WoRMS slow or unavailable, retry {attempt}", flush=True)
        time.sleep(15 * attempt)
    res.raise_for_status()
    return res


def worms_match(names: list[str], cache: dict) -> dict:
    """Return {input_name: AphiaRecord|None} using AphiaRecordsByMatchNames, 50 per call."""
    todo = [n for n in names if n not in cache]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        res = get(f"{WORMS}/AphiaRecordsByMatchNames",
                  params=[("scientificnames[]", n) for n in chunk] + [("marine_only", "false")])
        if res.status_code == 204:
            results = [[] for _ in chunk]
        else:
            res.raise_for_status()
            results = res.json()
        for name, matches in zip(chunk, results):
            best = None
            for m in matches or []:
                if m.get("match_type") in ("exact", "exact_genus", "phonetic", "near_1") and m.get("rank") == "Species":
                    best = m
                    break
            cache[name] = best
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        print(f"  WoRMS matched {min(i + 50, len(todo))}/{len(todo)}")
        time.sleep(0.5)
    return {n: cache.get(n) for n in names}


def worms_record(aphia_id: int, cache: dict) -> dict | None:
    key = f"id:{aphia_id}"
    if key not in cache:
        res = get(f"{WORMS}/AphiaRecordByAphiaID/{aphia_id}")
        cache[key] = res.json() if res.status_code == 200 else None
        CACHE.write_text(json.dumps(cache), encoding="utf-8")  # keep progress if a later call fails
        time.sleep(0.2)
    return cache[key]


def main() -> None:
    seed = read_csv(MANUAL / "species_seed.csv")
    seed_names = {s["scientific_name"].strip() for s in seed}

    counts = collections.Counter()
    occ_file = INTERIM / "occ_points.csv"
    if occ_file.exists():
        for r in read_csv(occ_file):
            name = (r["species"] or "").strip()
            if name and len(name.split()) == 2:
                counts[name] += 1
    candidates = sorted(seed_names | {n for n, c in counts.items() if c >= MIN_RECORDS})
    print(f"{len(seed_names)} seed + {len(candidates) - len(seed_names & set(candidates))} occurrence names "
          f"-> {len(candidates)} candidates")

    cache = load_cache()
    matches = worms_match(candidates, cache)

    accepted: dict[int, dict] = {}
    name_map, unmatched = [], []
    for name in candidates:
        m = matches[name]
        if not m:
            unmatched.append({"name": name, "records": counts.get(name, 0), "in_seed": name in seed_names})
            continue
        rec = m
        if m.get("status") != "accepted" and m.get("valid_AphiaID"):
            rec = worms_record(m["valid_AphiaID"], cache) or m
        if rec.get("class") not in FISH_CLASSES:
            continue  # birds, mammals, reptiles from the GBIF Chordata query
        aid = rec["AphiaID"]
        name_map.append({"input_name": name, "accepted_name": rec["scientificname"], "aphia_id": aid,
                         "status": m.get("status"), "match_type": m.get("match_type")})
        if aid not in accepted:
            accepted[aid] = {
                "scientific_name": rec["scientificname"],
                "authority": rec.get("authority") or "",
                "aphia_id": aid,
                "family": rec.get("family") or "",
                "order_name": rec.get("order") or "",
                "class_name": rec.get("class") or "",
                "is_marine": rec.get("isMarine"),
                "in_seed": False,
                "n_occurrence_records": 0,
            }
        accepted[aid]["in_seed"] |= name in seed_names
        accepted[aid]["n_occurrence_records"] += counts.get(name, 0)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")

    species = sorted(accepted.values(), key=lambda s: (not s["in_seed"], -s["n_occurrence_records"]))
    write_csv(PROCESSED / "species.csv", species)
    write_csv(INTERIM / "name_map.csv", name_map)
    write_csv(INTERIM / "unmatched_names.csv", unmatched, ["name", "records", "in_seed"])
    seed_missing = [n for n in seed_names if not any(r["input_name"] == n for r in name_map)]
    print(f"accepted fish species: {len(species)}  (seed kept: {sum(s['in_seed'] for s in species)}, "
          f"unmatched names: {len(unmatched)})")
    if seed_missing:
        print("WARNING seed names not resolved:", ", ".join(sorted(seed_missing)))


if __name__ == "__main__":
    main()
