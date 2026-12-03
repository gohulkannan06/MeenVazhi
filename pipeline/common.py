"""Shared helpers for pipeline scripts."""
from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "data" / "manual"
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

HTTP_HEADERS = {"User-Agent": "MeenVazhi-academic-prototype/0.1"}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = fieldnames or (list(rows[0]) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def circle_wkt(lat: float, lon: float, radius_km: float, n: int = 24) -> str:
    """Counter-clockwise WKT polygon approximating a circle (GBIF requires CCW)."""
    pts = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        dlat = radius_km / 111.0 * math.sin(a)
        dlon = radius_km / (111.0 * math.cos(math.radians(lat))) * math.cos(a)
        pts.append(f"{lon + dlon:.4f} {lat + dlat:.4f}")
    return "POLYGON((" + ",".join(pts) + "))"


def locations() -> list[dict]:
    return read_csv(MANUAL / "locations.csv")
