"""Step 13: licensed species photos from iNaturalist (taxon default photos).

For each species with dated records (plus all seed species):
  1. GET api.inaturalist.org/v1/taxa?q=<scientific name>&rank=species -> exact-name match only
  2. keep the default photo only if its licence is Creative Commons and allows reuse
     (CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA; MeenVazhi is non-commercial). ND / all-rights-reserved skipped.
  3. download once, make a 240 px thumb and a 500 px medium WebP with Pillow

Output: app/static/img/species/<aphia_id>_t.webp / _m.webp, data/processed/images.csv
Run: python -m pipeline.images        (re-runnable; API answers cached in data/interim)
"""
from __future__ import annotations

import io
import json
import time

import requests
from PIL import Image

from pipeline.common import HTTP_HEADERS, INTERIM, PROCESSED, ROOT, read_csv, write_csv

IMG_DIR = ROOT / "app" / "static" / "img" / "species"
API = "https://api.inaturalist.org/v1/taxa"
ALLOWED = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}
SIZES = {"t": 240, "m": 500}
CACHE = INTERIM / "inat_taxa_cache.json"


def wanted_species() -> list[dict]:
    species = read_csv(PROCESSED / "species.csv")
    dated = {r["scientific_name"] for r in read_csv(PROCESSED / "occurrences_obis_gbif.csv")}
    return [s for s in species if s["in_seed"] == "True" or s["scientific_name"] in dated]


def get(url: str, tries: int = 5, **kwargs) -> requests.Response:
    """GET that waits out short network drops (DNS failure, reset, timeout) instead of crashing."""
    for attempt in range(1, tries + 1):
        try:
            return requests.get(url, headers=HTTP_HEADERS, timeout=60, **kwargs)
        except (requests.ConnectionError, requests.Timeout):
            if attempt == tries:
                raise
            time.sleep(10 * attempt)


def lookup(name: str, cache: dict) -> dict | None:
    if name not in cache:
        res = get(API, params={"q": name, "rank": "species", "per_page": 3})
        if res.status_code == 429:
            time.sleep(30)
            return lookup(name, cache)
        res.raise_for_status()
        hit = next((t for t in res.json().get("results", []) if t.get("name") == name), None)
        photo = (hit or {}).get("default_photo") or None
        cache[name] = None if not photo else {
            "url": photo.get("medium_url"), "licence": photo.get("license_code"),
            "attribution": photo.get("attribution"), "taxon_id": hit.get("id"),
        }
        time.sleep(1.0)  # iNaturalist asks for <= 1 request per second
    return cache[name]


def save_webp(data: bytes, aphia: str) -> tuple[str, str]:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    out = {}
    for key, width in SIZES.items():
        im = img.copy()
        im.thumbnail((width, width))
        path = IMG_DIR / f"{aphia}_{key}.webp"
        im.save(path, "WEBP", quality=72, method=6)
        out[key] = f"/static/img/species/{path.name}"
    return out["t"], out["m"]


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    species = wanted_species()
    print(f"looking up photos for {len(species)} species", flush=True)
    rows, skipped = [], {"no photo": 0, "licence not reusable": 0, "download failed": 0}
    for i, s in enumerate(species, 1):
        name, aphia = s["scientific_name"], s["aphia_id"]
        try:
            info = lookup(name, cache)
        except (requests.ConnectionError, requests.Timeout):
            CACHE.write_text(json.dumps(cache), encoding="utf-8")  # keep progress; re-run to resume
            raise SystemExit(f"network unavailable at {i}/{len(species)}; progress saved, run again to resume")
        if i % 50 == 0:
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            print(f"  {i}/{len(species)}", flush=True)
        if not info or not info["url"]:
            skipped["no photo"] += 1
            continue
        if (info["licence"] or "").lower() not in ALLOWED:
            skipped["licence not reusable"] += 1
            continue
        thumb, medium = f"/static/img/species/{aphia}_t.webp", f"/static/img/species/{aphia}_m.webp"
        if not (IMG_DIR / f"{aphia}_m.webp").exists():
            try:
                thumb, medium = save_webp(get(info["url"]).content, aphia)
            except Exception:
                skipped["download failed"] += 1
                continue
        rows.append({"scientific_name": name, "file_thumb": thumb, "file_medium": medium,
                     "original_url": f"https://www.inaturalist.org/taxa/{info['taxon_id']}",
                     "author": (info["attribution"] or "iNaturalist contributor")[:200],
                     "licence": info["licence"].upper(), "source_code": "INATURALIST"})
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    write_csv(PROCESSED / "images.csv", rows)
    size_mb = sum(p.stat().st_size for p in IMG_DIR.glob("*.webp")) / 1e6
    print(f"images: {len(rows)}/{len(species)}  ({size_mb:.1f} MB)  skipped: {skipped}")


if __name__ == "__main__":
    main()
