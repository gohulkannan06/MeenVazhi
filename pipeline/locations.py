"""Step 01: validate locations and (optionally) cross-check coordinates with OpenStreetMap.

Run:  python -I pipeline/locations.py            # validate + write processed CSV
      python -I pipeline/locations.py --osm      # also query Nominatim (1 request/second)

The OSM check only *reports* the distance between our coordinates and OSM's best match;
a human decides whether to update locations.csv and set coords_verified=yes.
"""
from __future__ import annotations

import csv
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "manual" / "locations.csv"
OUT = ROOT / "data" / "processed" / "locations.csv"

# Rough bounding box for the Tamil Nadu + Puducherry coast.
LAT_RANGE = (7.9, 13.7)
LON_RANGE = (76.9, 80.6)

OSM_QUERIES = {
    "chennai-kasimedu": "Kasimedu Fishing Harbour, Chennai",
    "pulicat": "Pulicat, Tiruvallur, Tamil Nadu",
    "cuddalore": "Cuddalore Fishing Harbour",
    "puducherry": "Thengaithittu, Puducherry",
    "karaikal": "Karaikal Fishing Harbour",
    "nagapattinam": "Nagapattinam Fishing Harbour",
    "mandapam-rameswaram": "Mandapam, Ramanathapuram, Tamil Nadu",
    "thoothukudi": "Thoothukudi Fishing Harbour",
    "kanyakumari": "Kanyakumari, Tamil Nadu",
    "colachel": "Colachel, Kanyakumari, Tamil Nadu",
    "mamallapuram": "Mamallapuram, Tamil Nadu",
    "marakkanam": "Marakkanam, Tamil Nadu",
    "parangipettai": "Parangipettai, Tamil Nadu",
    "tharangambadi": "Tharangambadi, Tamil Nadu",
    "kodiyakkarai": "Kodiyakkarai, Nagapattinam, Tamil Nadu",
    "muthupet": "Muthupet, Thiruvarur, Tamil Nadu",
    "mallipattinam": "Mallipattinam, Thanjavur, Tamil Nadu",
    "kottaipattinam": "Kottaipattinam, Pudukkottai, Tamil Nadu",
    "thondi": "Thondi, Ramanathapuram, Tamil Nadu",
    "tiruchendur": "Tiruchendur, Tamil Nadu",
    "thengapattinam": "Thengapattinam",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def load() -> list[dict]:
    with SRC.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def validate(rows: list[dict]) -> list[str]:
    errors, slugs = [], set()
    for r in rows:
        if r["slug"] in slugs:
            errors.append(f"duplicate slug {r['slug']}")
        slugs.add(r["slug"])
        lat, lon = float(r["latitude"]), float(r["longitude"])
        if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LON_RANGE[0] <= lon <= LON_RANGE[1]):
            errors.append(f"{r['slug']}: coordinates outside TN/PY coast box")
        if r["state"] not in ("Tamil Nadu", "Puducherry"):
            errors.append(f"{r['slug']}: bad state {r['state']}")
        if r["coast"] not in ("East", "West"):
            errors.append(f"{r['slug']}: bad coast {r['coast']}")
        if not r["name_ta"].strip():
            errors.append(f"{r['slug']}: missing Tamil name")
    return errors


def osm_check(rows: list[dict]) -> None:
    import requests

    headers = {"User-Agent": "MeenVazhi-academic-prototype/0.1"}
    for r in rows:
        q = OSM_QUERIES.get(r["slug"])
        if not q:
            continue
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "format": "json", "limit": 1, "countrycodes": "in"},
            headers=headers, timeout=20,
        )
        hits = resp.json() if resp.ok else []
        if hits:
            olat, olon = float(hits[0]["lat"]), float(hits[0]["lon"])
            d = haversine_km(float(r["latitude"]), float(r["longitude"]), olat, olon)
            flag = "OK" if d <= 5 else "CHECK"
            print(f"{r['slug']:22s} ours=({r['latitude']},{r['longitude']}) "
                  f"osm=({olat:.4f},{olon:.4f}) d={d:5.1f} km {flag}  [{hits[0]['display_name'][:60]}]")
        else:
            print(f"{r['slug']:22s} no OSM match for {q!r}")
        time.sleep(1.1)  # Nominatim usage policy: max 1 request/second


def main() -> None:
    rows = load()
    errors = validate(rows)
    if errors:
        sys.exit("QA failed:\n  " + "\n  ".join(errors))
    if "--osm" in sys.argv:
        osm_check(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} locations -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
