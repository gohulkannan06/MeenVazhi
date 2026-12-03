from flask import Blueprint, abort, jsonify, request

from ..extensions import db
from ..models import Location, Source, Species
from ..services import catalogue
from ..services.search import search

bp = Blueprint("api", __name__)


def _location_or_404(slug: str) -> Location:
    loc = Location.query.filter_by(slug=slug, is_active=True).first()
    if loc is None:
        abort(404, description=f"Unknown location '{slug}'")
    return loc


def _species_or_404(species_id: int) -> Species:
    sp = db.session.get(Species, species_id)
    if sp is None:
        abort(404, description=f"Unknown species id {species_id}")
    return sp


@bp.errorhandler(400)
@bp.errorhandler(404)
def _json_error(err):
    return jsonify(error=err.description), err.code


@bp.get("/meta")
def meta():
    return catalogue.meta()


@bp.get("/locations")
def locations():
    locs = Location.query.filter_by(is_active=True).order_by(Location.latitude.desc()).all()
    return jsonify([l.to_dict() for l in locs])


@bp.get("/locations/<slug>/species")
def location_species(slug: str):
    loc = _location_or_404(slug)
    month = request.args.get("month", type=int)
    if month is None or not 1 <= month <= 12:
        abort(400, description="month must be an integer 1-12")
    return catalogue.location_month(loc, month)


@bp.get("/species/<int:species_id>")
def species(species_id: int):
    return catalogue.species_detail(_species_or_404(species_id))


@bp.get("/species/<int:species_id>/seasonality")
def species_seasonality(species_id: int):
    return catalogue.seasonality(_species_or_404(species_id))


@bp.get("/species/search")
def species_search():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify([])
    hits = search(q)
    out = []
    for h in hits:
        sp = db.session.get(Species, h["species_id"])
        out.append(catalogue.species_card(sp) | {"matched": h["matched"], "matched_lang": h["matched_lang"],
                                                   "score": h["score"]})
    return jsonify(out)


@bp.get("/stats/location/<slug>")
def stats_location(slug: str):
    return catalogue.location_stats(_location_or_404(slug))


@bp.get("/stats/state/<state>")
def stats_state(state: str):
    names = {"tamil-nadu": "Tamil Nadu", "puducherry": "Puducherry"}
    if state not in names:
        abort(404, description="state must be 'tamil-nadu' or 'puducherry'")
    return catalogue.state_stats(names[state])


@bp.get("/sources")
def sources():
    return jsonify([s.to_dict() for s in Source.query.order_by(Source.code).all()])


@bp.get("/offline-pack/<slug>")
def offline_pack(slug: str):
    """Everything a phone needs to browse one location offline (pages are cached by the browser)."""
    from flask import url_for

    from ..i18n import current_lang
    from ..models import Occurrence

    loc = _location_or_404(slug)
    species_ids = sorted({sid for (sid,) in db.session.query(Occurrence.species_id)
                          .filter(Occurrence.location_id == loc.id).distinct()})
    page_urls = ([url_for("web.index"), "/offline"]
                 + [url_for("web.location", slug=slug, month=m) for m in range(1, 13)]
                 + [url_for("web.species", species_id=sid) for sid in species_ids])
    image_urls = []
    for sid in species_ids:
        sp = db.session.get(Species, sid)
        for im in sp.images[:1]:
            image_urls += [im.file_thumb, im.file_medium]
    meta = catalogue.meta()
    return {"location": loc.to_dict(), "data_version": meta["data_version"], "lang": current_lang(),
            "species_ids": species_ids, "page_urls": page_urls, "image_urls": image_urls}


@bp.get("/identify")
def identify_species():
    from ..services.identify import identify, parse_filters

    kw, errors = parse_filters(request.args)
    if errors:
        abort(400, description="; ".join(errors))
    return identify(**kw)
