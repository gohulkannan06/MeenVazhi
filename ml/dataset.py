"""Collect training photos for the photo-ID model from iNaturalist.

Classes: marine fish recorded at our locations (team seed species first, then by number of records)
that have at least MIN_PHOTOS research-grade, openly licensed observations. One photo per
observation, so near-identical shots never land on both sides of the train/test split.

Output (not in git): data/raw/mlfish/images/<aphia_id>/<photo_id>.jpg
                     data/raw/mlfish/manifest.csv   (class, observer, licence, attribution)
                     data/raw/mlfish/classes.csv

Run: python -m ml.dataset        (resumable)
"""
from __future__ import annotations

import io
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image

from pipeline.common import HTTP_HEADERS, PROCESSED, RAW, read_csv, write_csv
from pipeline.images import get

OUT = RAW / "mlfish"
API = "https://api.inaturalist.org/v1"
LICENCES = "cc0,cc-by,cc-by-sa,cc-by-nc,cc-by-nc-sa"
MIN_PHOTOS = 60
PER_CLASS = 150
MAX_CLASSES = 150
MAX_SIDE = 384


def candidates() -> list[dict]:
    species = {r["scientific_name"]: r for r in read_csv(PROCESSED / "species.csv")}
    waters = {r["scientific_name"]: r.get("waters", "") for r in read_csv(PROCESSED / "species_facts.csv")}
    records: Counter = Counter()
    for r in read_csv(PROCESSED / "occurrences_obis_gbif.csv"):
        records[r["scientific_name"]] += int(r.get("record_count") or 1)
    names = [n for n, s in species.items() if s["in_seed"] == "True" or n in records]
    names = [n for n in names if not waters.get(n) or "marine" in waters[n]]
    names.sort(key=lambda n: (species[n]["in_seed"] != "True", -records[n], n))
    return [species[n] for n in names]


def api(path: str, params: dict) -> dict:
    while True:
        res = get(f"{API}/{path}", params=params)
        time.sleep(1.0)  # iNaturalist asks for <= 1 request per second
        if res.status_code == 429:
            time.sleep(60)
            continue
        res.raise_for_status()
        return res.json()


def observations(name: str, cache_dir) -> list[dict]:
    """Up to PER_CLASS photos (one per observation) for an exact species name."""
    cache = cache_dir / (name.replace(" ", "_") + ".json")
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    taxa = api("taxa", {"q": name, "rank": "species", "per_page": 3}).get("results", [])
    taxon = next((t for t in taxa if t.get("name") == name), None)
    rows: list[dict] = []
    if taxon and taxon.get("observations_count", 0) >= MIN_PHOTOS:
        res = api("observations", {"taxon_id": taxon["id"], "quality_grade": "research", "photos": "true",
                                   "photo_license": LICENCES, "per_page": 200, "order_by": "votes"})
        for obs in res.get("results", []):
            photo = next((p for p in obs.get("photos", [])
                          if (p.get("license_code") or "") in LICENCES.split(",") and p.get("url")), None)
            if photo:
                rows.append({"photo_id": photo["id"], "url": photo["url"].replace("/square.", "/medium."),
                             "licence": photo["license_code"].upper(), "attribution": photo.get("attribution", ""),
                             "observer": (obs.get("user") or {}).get("id", 0), "observation_id": obs["id"]})
    rows = rows[:PER_CLASS]
    cache.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def download(job: tuple) -> bool:
    url, path = job
    if path.exists():
        return True
    try:
        res = requests.get(url, headers=HTTP_HEADERS, timeout=60)
        res.raise_for_status()
        im = Image.open(io.BytesIO(res.content)).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        tmp = path.with_suffix(".part")
        im.save(tmp, "JPEG", quality=90)
        tmp.replace(path)
        return True
    except Exception as exc:  # one bad photo must not stop the run
        print(f"    skipped {url}: {type(exc).__name__}", flush=True)
        return False


def main() -> None:
    cache_dir = OUT / "api_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    classes, manifest = [], []
    pool = ThreadPoolExecutor(max_workers=6)
    todo = candidates()
    print(f"candidate species: {len(todo)}", flush=True)
    for i, sp in enumerate(todo, 1):
        if len(classes) >= MAX_CLASSES:
            break
        name, aphia = sp["scientific_name"], sp["aphia_id"]
        rows = observations(name, cache_dir)
        if len(rows) < MIN_PHOTOS:
            continue
        folder = OUT / "images" / aphia
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / f"{r['photo_id']}.jpg" for r in rows]
        ok = list(pool.map(download, [(r["url"], p) for r, p in zip(rows, paths)]))
        got = [(r, p) for r, p, good in zip(rows, paths, ok) if good]
        if len(got) < MIN_PHOTOS:
            continue
        classes.append({"aphia_id": aphia, "scientific_name": name, "n_photos": len(got)})
        manifest += [{"aphia_id": aphia, "file": p.relative_to(OUT).as_posix(), "observer": r["observer"],
                      "observation_id": r["observation_id"], "licence": r["licence"],
                      "attribution": r["attribution"]} for r, p in got]
        write_csv(OUT / "classes.csv", classes)
        write_csv(OUT / "manifest.csv", manifest)
        print(f"  [{len(classes)}/{MAX_CLASSES}] {name}: {len(got)} photos (candidate {i})", flush=True)
    print(f"done: {len(classes)} classes, {len(manifest)} photos")


if __name__ == "__main__":
    main()
