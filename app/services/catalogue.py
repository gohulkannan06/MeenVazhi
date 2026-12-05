"""Read-side queries shared by the JSON API and the HTML pages."""
from __future__ import annotations

import math
from collections import defaultdict

from sqlalchemy import func

from ..extensions import db
from ..models import (DataMeta, FishingBanPeriod, Location, Occurrence, Source, Species,
                      StateLanding)

DISCLAIMER_EN = "Records show documented past presence, not guaranteed availability on any day."
DISCLAIMER_TA = ("இவை கடந்த காலப் பதிவுகள் மட்டுமே; குறிப்பிட்ட நாளில் அந்த மீன் கிடைக்கும் "
                 "என்பதற்கான உத்தரவாதம் அல்ல.")
CONFIDENCE_RANK = {"high": 3, "medium": 2, "low": 1}


def meta() -> dict:
    rows = {m.meta_key: m.meta_value for m in DataMeta.query.all()}
    return {
        "data_version": rows.get("data_version"),
        "last_updated": rows.get("last_updated"),
        "counts": {
            "locations": Location.query.count(),
            "species": Species.query.count(),
            "occurrences": Occurrence.query.count(),
        },
    }


def location_species_count(location: Location) -> int:
    return (db.session.query(func.count(func.distinct(Occurrence.species_id)))
            .filter(Occurrence.location_id == location.id).scalar() or 0)


THIN_LOCATION = 10  # fewer documented species than this and the page points elsewhere


def _distance_km(a: Location, b: Location) -> float:
    p1, p2 = math.radians(float(a.latitude)), math.radians(float(b.latitude))
    dl = math.radians(float(b.longitude) - float(a.longitude))
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def nearby_with_records(location: Location, limit: int = 3) -> list[dict]:
    """For a thinly documented place: the nearest places that have at least THIN_LOCATION species."""
    counts = dict(db.session.query(Occurrence.location_id, func.count(func.distinct(Occurrence.species_id)))
                  .group_by(Occurrence.location_id).all())
    if counts.get(location.id, 0) >= THIN_LOCATION:
        return []
    others = [l for l in Location.query.filter_by(is_active=True) if counts.get(l.id, 0) >= THIN_LOCATION]
    others.sort(key=lambda l: _distance_km(location, l))
    return [{"location": l, "km": round(_distance_km(location, l)), "species": counts[l.id]} for l in others[:limit]]


def species_card(sp: Species) -> dict:
    img = sp.primary_image()
    return {
        "id": sp.id,
        "scientific": sp.scientific_name,
        "en": sp.preferred_name("en"),
        "ta": sp.preferred_name("ta"),
        "ta_latn": sp.preferred_name("ta_latn"),
        "family": sp.family,
        "group": sp.taxon_group,
        "thumb": img.file_thumb if img else None,
        "protected": sp.is_protected,
        "inland": sp.is_inland,
    }


def ban_for(location: Location, month: int) -> dict | None:
    for ban in FishingBanPeriod.query.filter_by(coast=location.coast).all():
        if ban.covers_month(month):
            return {"coast": ban.coast,
                    "from": f"{ban.start_day:02d}-{ban.start_month:02d}",
                    "to": f"{ban.end_day:02d}-{ban.end_month:02d}",
                    "applies_to": ban.applies_to}
    return None


def location_month(location: Location, month: int) -> dict:
    """Species documented at a location in a month, plus 'known from area, month not documented'."""
    rows = (Occurrence.query.filter_by(location_id=location.id)
            .filter((Occurrence.month == month) | (Occurrence.month.is_(None))).all())
    by_species: dict[int, dict] = {}
    for o in rows:
        entry = by_species.setdefault(o.species_id, {
            "species": o.species, "evidence": set(), "n": 0, "latest_year": None,
            "confidence": 0, "dated": False, "sources": set()})
        entry["evidence"].add(o.evidence_type)
        entry["n"] += o.record_count
        entry["sources"].add(o.source.code)
        entry["confidence"] = max(entry["confidence"], CONFIDENCE_RANK[o.confidence])
        if o.month is not None:
            entry["dated"] = True
        if o.year and (entry["latest_year"] is None or o.year > entry["latest_year"]):
            entry["latest_year"] = o.year

    documented, checklist_only = [], []
    for e in by_species.values():
        card = species_card(e["species"]) | {
            "evidence_types": sorted(e["evidence"]),
            "n_records": e["n"],
            "latest_year": e["latest_year"],
            "best_confidence": {v: k for k, v in CONFIDENCE_RANK.items()}[e["confidence"]],
            "sources": sorted(e["sources"]),
        }
        (documented if e["dated"] else checklist_only).append(card)
    documented.sort(key=lambda c: (-c["n_records"], c["scientific"]))
    checklist_only.sort(key=lambda c: c["scientific"])
    return {
        "location": location.to_dict(),
        "month": month,
        "ban": ban_for(location, month),
        "documented": documented,
        "checklist_only": checklist_only,
        "disclaimer": {"en": DISCLAIMER_EN, "ta": DISCLAIMER_TA},
    }


def species_detail(sp: Species) -> dict:
    occ = Occurrence.query.filter_by(species_id=sp.id).all()
    where: dict[str, dict] = {}
    sources: dict[str, Source] = {}
    for o in occ:
        w = where.setdefault(o.location.slug, {"location": o.location.to_dict(), "months": set(),
                                               "evidence_types": set(), "n_records": 0})
        if o.month:
            w["months"].add(o.month)
        w["evidence_types"].add(o.evidence_type)
        w["n_records"] += o.record_count
        sources[o.source.code] = o.source
    for n in sp.names:
        if n.source_id:
            src = db.session.get(Source, n.source_id)
            sources[src.code] = src

    landings = []
    if sp.resource_group_id:
        q = (StateLanding.query.filter_by(resource_group_id=sp.resource_group_id)
             .order_by(StateLanding.state, StateLanding.year).all())
        landings = [{"state": l.state, "year": l.year, "tonnes": float(l.landings_tonnes),
                     "source": l.source.code} for l in q]
        for l in q:
            sources[l.source.code] = l.source

    cons = sp.conservation
    return species_card(sp) | {
        "authority": sp.authority,
        "aphia_id": sp.aphia_id,
        "order": sp.order_name,
        "names": [{"lang": n.lang, "name": n.name, "preferred": n.is_preferred,
                   "field_verified": n.field_verified, "region_note": n.region_note} for n in sp.names],
        "facts": {"max_length_cm": float(sp.max_length_cm) if sp.max_length_cm else None,
                  "depth_min_m": sp.depth_min_m, "depth_max_m": sp.depth_max_m,
                  "habitat": sp.habitat, "waters": sp.waters.split(",") if sp.waters else [], "fishery_importance": sp.fishery_importance,
                  "identifying_features_en": sp.identifying_features_en,
                  "identifying_features_ta": sp.identifying_features_ta},
        "images": [{"thumb": i.file_thumb, "medium": i.file_medium, "author": i.author,
                    "licence": i.licence, "original_url": i.original_url} for i in sp.images],
        "conservation": ({"iucn": cons.iucn_category, "iucn_year": cons.iucn_year, "wpa_schedule": cons.wpa_schedule,
                          "note_en": cons.note_en, "note_ta": cons.note_ta} if cons else None),
        "resource_group": sp.resource_group.name if sp.resource_group else None,
        "group_landings": landings,
        "recorded_at": [w | {"months": sorted(w["months"]), "evidence_types": sorted(w["evidence_types"])}
                        for w in sorted(where.values(), key=lambda x: -x["n_records"])],
        "sources": [s.to_dict() for s in sources.values()],
    }


def seasonality(sp: Species) -> dict:
    """Matrix of record counts: one row per location, 12 month columns. 0 means no record."""
    rows = (db.session.query(Occurrence.location_id, Occurrence.month, func.sum(Occurrence.record_count))
            .filter(Occurrence.species_id == sp.id, Occurrence.month.isnot(None))
            .group_by(Occurrence.location_id, Occurrence.month).all())
    grid = defaultdict(lambda: [0] * 12)
    for loc_id, month, n in rows:
        grid[loc_id][month - 1] = int(n)
    locs = Location.query.order_by(Location.latitude.desc()).all()
    return {"species_id": sp.id, "months": list(range(1, 13)),
            "rows": [{"location": l.slug, "name_en": l.name_en, "name_ta": l.name_ta, "counts": grid[l.id]}
                     for l in locs]}


def location_stats(location: Location) -> dict:
    rows = (db.session.query(Occurrence.month, func.count(func.distinct(Occurrence.species_id)))
            .filter(Occurrence.location_id == location.id, Occurrence.month.isnot(None))
            .group_by(Occurrence.month).all())
    per_month = [0] * 12
    for m, n in rows:
        per_month[m - 1] = n
    fam = (db.session.query(Species.family, func.count(func.distinct(Species.id)))
           .join(Occurrence, Occurrence.species_id == Species.id)
           .filter(Occurrence.location_id == location.id)
           .group_by(Species.family).order_by(func.count(func.distinct(Species.id)).desc()).limit(8).all())
    ev = (db.session.query(Occurrence.evidence_type, func.sum(Occurrence.record_count))
          .filter(Occurrence.location_id == location.id).group_by(Occurrence.evidence_type).all())
    return {"location": location.slug, "species_per_month": per_month,
            "top_families": [{"family": f or "Unknown", "species": n} for f, n in fam],
            "evidence_mix": {e: int(n) for e, n in ev}}


def state_stats(state: str) -> dict:
    totals = (StateLanding.query.filter_by(state=state, resource_group_id=None, quarter=None)
              .order_by(StateLanding.year).all())
    series: dict[int, dict] = {}
    for t in totals:
        # Prefer the exact CMFRI yearly table; MFIS 265 (chart values, 2 decimals of lakh t) fills other years.
        exact = not t.source.code.startswith("CMFRI_MFIS")
        if t.year not in series or exact:
            series[t.year] = {"year": t.year, "tonnes": float(t.landings_tonnes), "source": t.source.code}
    return {"state": state, "annual_totals": [series[y] for y in sorted(series)]}
