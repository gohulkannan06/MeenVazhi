from datetime import date

from flask import Blueprint, abort, make_response, redirect, render_template, request, url_for

from ..extensions import db
from ..i18n import LANGS
from ..models import Location, Source, Species
from ..services import catalogue
from ..services.search import search

bp = Blueprint("web", __name__)


def _locations():
    return Location.query.filter_by(is_active=True).order_by(Location.latitude.desc()).all()


@bp.get("/")
def index():
    locs = _locations()
    counts = {l.slug: catalogue.location_species_count(l) for l in locs}
    return render_template("index.html", locations=locs, counts=counts, this_month=date.today().month,
                           loc_dicts=[l.to_dict() for l in locs])


@bp.get("/go")
def go():
    """Form target on the home page: redirect to the chosen location and month."""
    slug = request.args.get("location", "")
    month = request.args.get("month", type=int) or date.today().month
    return redirect(url_for("web.location", slug=slug, month=month))


@bp.get("/location/<slug>")
def location(slug: str):
    loc = Location.query.filter_by(slug=slug, is_active=True).first_or_404()
    month = request.args.get("month", type=int) or date.today().month
    if not 1 <= month <= 12:
        abort(404)
    view = catalogue.location_month(loc, month)
    stats = catalogue.location_stats(loc)
    return render_template("location.html", loc=loc, view=view, stats=stats, month=month,
                           locations=_locations())


@bp.get("/species/<int:species_id>")
def species(species_id: int):
    sp = db.session.get(Species, species_id) or abort(404)
    return render_template("species.html", sp=catalogue.species_detail(sp),
                           season=catalogue.seasonality(sp))


@bp.get("/search")
def search_page():
    q = request.args.get("q", "").strip()
    results = []
    if len(q) >= 2:
        for h in search(q, limit=20):
            results.append(catalogue.species_card(db.session.get(Species, h["species_id"])) | h)
    return render_template("search.html", q=q, results=results)


@bp.get("/identify")
def identify_page():
    from ..services.identify import identify, parse_filters

    kw, errors = parse_filters(request.args)
    if errors:
        kw = {}
    chosen = any(v is not None for v in kw.values())
    view = identify(**kw) if chosen else None
    return render_template("identify.html", view=view, args=request.args, locations=_locations(),
                           errors=errors)


@bp.get("/map")
def map_page():
    locs = _locations()
    counts = {l.slug: catalogue.location_species_count(l) for l in locs}
    return render_template("map.html", locations=locs, counts=counts, this_month=date.today().month,
                           loc_dicts=[l.to_dict() for l in locs])


@bp.get("/sources")
def sources():
    return render_template("sources.html", sources=Source.query.order_by(Source.source_type, Source.code).all())


@bp.get("/about")
def about():
    return render_template("about.html", meta=catalogue.meta())


@bp.get("/lang/<code>")
def set_lang(code: str):
    if code not in LANGS:
        abort(404)
    target = request.args.get("next") or url_for("web.index")
    if not target.startswith("/"):
        target = url_for("web.index")  # avoid open redirects
    resp = make_response(redirect(target))
    resp.set_cookie("lang", code, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp
