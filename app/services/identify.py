"""Rule-based "identify by features": narrow the species list by traits a non-expert can see.

Only traits backed by data are used: FishBase body shape, maximum length, water-column habitat,
and the WoRMS order for sharks, rays and flatfishes. Colour and markings are not used because no
structured, citable source covers them for these species.
"""
from __future__ import annotations

from sqlalchemy import func

from ..extensions import db
from ..models import Location, Occurrence, Species
from .catalogue import species_card

RAY_ORDERS = {"Myliobatiformes", "Torpediniformes", "Rhinopristiformes"}
SHAPES = ("fusiform", "elongated", "deep", "eel", "flatfish", "ray", "shark")
SIZES = {"small": (0, 30), "medium": (30, 100), "large": (100, 10_000)}
WATERS = {
    "surface": {"pelagic-neritic", "pelagic-oceanic", "bathypelagic"},
    "bottom": {"demersal", "bathydemersal", "benthopelagic"},
    "reef": {"reef-associated"},
}


def shape_of(sp: Species) -> str | None:
    if sp.taxon_group == "shark_ray":
        return "ray" if sp.order_name in RAY_ORDERS else "shark"
    if sp.order_name == "Pleuronectiformes":  # soles, flounders, turbots lie on one side
        return "flatfish"
    return sp.body_shape


def identify(shape: str | None = None, size: str | None = None, water: str | None = None,
             location: Location | None = None, month: int | None = None, limit: int = 60) -> dict:
    """Return matching species, those recorded at the chosen place/month first, then by record count."""
    records = dict(db.session.query(Occurrence.species_id, func.sum(Occurrence.record_count))
                   .group_by(Occurrence.species_id).all())
    here: set[int] = set()
    if location is not None:
        q = db.session.query(Occurrence.species_id).filter(Occurrence.location_id == location.id)
        if month:
            q = q.filter(Occurrence.month == month)
        here = {sid for (sid,) in q.distinct()}

    matches = []
    for sp in Species.query.filter(Species.taxon_group.in_(("finfish", "shark_ray"))).all():
        if shape and shape_of(sp) != shape:
            continue
        if size:
            lo, hi = SIZES[size]
            if sp.max_length_cm is None or not lo <= float(sp.max_length_cm) < hi:
                continue
        if water and sp.habitat not in WATERS[water]:
            continue
        if location is not None and sp.id not in here:
            continue
        matches.append(sp)

    matches.sort(key=lambda s: (-(records.get(s.id) or 0), s.scientific_name))
    cards = []
    for sp in matches[:limit]:
        card = species_card(sp)
        card |= {"shape": shape_of(sp), "max_length_cm": float(sp.max_length_cm) if sp.max_length_cm else None,
                 "habitat": sp.habitat, "n_records": int(records.get(sp.id) or 0)}
        cards.append(card)
    return {"total": len(matches), "results": cards,
            "filters": {"shape": shape, "size": size, "water": water,
                        "location": location.slug if location else None, "month": month}}


def parse_filters(args) -> tuple[dict, list[str]]:
    """Validate query-string filters; returns (kwargs for identify, list of error messages)."""
    errors, kw = [], {}
    for key, allowed in (("shape", SHAPES), ("size", tuple(SIZES)), ("water", tuple(WATERS))):
        v = (args.get(key) or "").strip()
        if v:
            if v not in allowed:
                errors.append(f"{key} must be one of {', '.join(allowed)}")
            kw[key] = v
    slug = (args.get("location") or "").strip()
    if slug:
        loc = Location.query.filter_by(slug=slug, is_active=True).first()
        if loc is None:
            errors.append(f"unknown location '{slug}'")
        kw["location"] = loc
    month = (args.get("month") or "").strip()
    if month:
        if not month.isdigit() or not 1 <= int(month) <= 12:
            errors.append("month must be an integer 1-12")
        else:
            kw["month"] = int(month)
    return kw, errors
