"""Step 09: global IUCN Red List category for every recorded species (IUCN Red List API v4).

Needs a free API token (https://api.iucnredlist.org/users/sign_up) in .env as IUCN_TOKEN.
Without a token this step prints a note and writes nothing; the app then shows no IUCN row.
NOTE: written against the v4 documentation and not yet run against the live API (no token yet).
Check the first few rows of the output against iucnredlist.org before relying on it.

Output data/processed/species_iucn.csv  (scientific_name, iucn_category, iucn_year, assessment_id)
The IUCN terms of use require citation; the loader attaches the IUCN_REDLIST source.

Run: python -m pipeline.iucn
"""
from __future__ import annotations

import json
import os
import time

import requests
from dotenv import load_dotenv

from pipeline.common import HTTP_HEADERS, INTERIM, PROCESSED, ROOT, read_csv, write_csv

API = "https://api.iucnredlist.org/api/v4/taxa/scientific_name"
CACHE = INTERIM / "iucn_cache.json"
OUTPUT = PROCESSED / "species_iucn.csv"
CATEGORIES = {"NE", "DD", "LC", "NT", "VU", "EN", "CR", "EW", "EX"}


def latest_global(payload: dict) -> dict | None:
    """Pick the latest assessment with global scope from a v4 taxon response."""
    best = None
    for a in payload.get("assessments", []):
        scopes = {(s.get("description") or {}).get("en", "") for s in a.get("scopes", [])}
        if scopes and "Global" not in scopes:
            continue
        if a.get("latest") or best is None:
            best = a
    if not best:
        return None
    code = best.get("red_list_category_code")
    if code not in CATEGORIES:
        return None
    return {"iucn_category": code, "iucn_year": str(best.get("year_published") or ""),
            "assessment_id": str(best.get("assessment_id") or "")}


def main() -> None:
    load_dotenv(ROOT / ".env")
    token = os.getenv("IUCN_TOKEN", "").strip()
    if not token:
        print("IUCN_TOKEN not set in .env; skipping (sign up at https://api.iucnredlist.org)")
        return
    INTERIM.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    species = [r["scientific_name"] for r in read_csv(PROCESSED / "species.csv")]
    headers = HTTP_HEADERS | {"Authorization": f"Bearer {token}"}
    for i, name in enumerate(species, 1):
        if name in cache:
            continue
        genus, _, epithet = name.partition(" ")
        r = requests.get(API, params={"genus_name": genus, "species_name": epithet}, headers=headers, timeout=30)
        if r.status_code == 404:
            cache[name] = None
        elif r.status_code == 401:
            raise SystemExit("IUCN API rejected the token (401)")
        else:
            r.raise_for_status()
            cache[name] = latest_global(r.json())
        if i % 25 == 0:
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            print(f"  {i}/{len(species)}", flush=True)
        time.sleep(0.5)  # be gentle with a free API
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    rows = [{"scientific_name": n} | v for n, v in cache.items() if v]
    write_csv(OUTPUT, rows, fieldnames=["scientific_name", "iucn_category", "iucn_year", "assessment_id"])
    print(f"IUCN categories: {len(rows)}/{len(species)} -> {OUTPUT.name}")


if __name__ == "__main__":
    main()
