from datetime import date

from flask import Blueprint, abort, make_response, redirect, render_template, request, url_for
from sqlalchemy import func

from ..extensions import db, limiter
from ..i18n import LANGS
from ..models import Location, Occurrence, Source, Species
from ..services import catalogue
from ..security import csrf_protect
from ..services.search import search

bp = Blueprint("web", __name__)


def _locations():
    return Location.query.filter_by(is_active=True).order_by(Location.latitude.desc()).all()


@bp.get("/")
def index():
    locs = _locations()
    counts = {l.slug: catalogue.location_species_count(l) for l in locs}
    n_species = db.session.query(func.count(func.distinct(Occurrence.species_id))).scalar()
    return render_template("index.html", locations=locs, counts=counts, this_month=date.today().month,
                           loc_dicts=[l.to_dict() for l in locs], n_species=n_species)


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
                           locations=_locations(), nearby=catalogue.nearby_with_records(loc))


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
    suggestions = []
    if len(q) >= 2 and not results:  # nothing close enough: offer looser matches, clearly labelled
        suggestions = [catalogue.species_card(db.session.get(Species, h["species_id"]))
                       for h in search(q, limit=5, min_score=40)]
    return render_template("search.html", q=q, results=results, suggestions=suggestions)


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


@bp.route("/photo-id", methods=["GET", "POST"])
@limiter.limit("30 per hour", methods=["POST"])
@csrf_protect
def photo_id():
    """Name a fish from a photo. The photo is analysed in memory and never stored."""
    from ..services import photoid

    result, error = None, None
    if request.method == "POST":
        upload = request.files.get("photo")
        try:
            if not upload or not upload.filename:
                raise photoid.PhotoIdError("photoid_need_photo")
            result = photoid.identify(upload.read())
            result["candidates"] = [c | {"card": catalogue.species_card(db.session.get(Species, c["species_id"]))}
                                    for c in result["candidates"]]
        except photoid.PhotoIdError as exc:
            error = str(exc)
    return render_template("photo_id.html", result=result, error=error, available=photoid.available())


@bp.route("/sighting", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
@csrf_protect
def sighting():
    """Anyone can report a fish they saw; it shows up only after an admin approves it."""
    from ..services.sightings import SightingError, submit

    error, done = None, False
    form = request.form if request.method == "POST" else request.args
    if request.method == "POST":
        if form.get("website"):  # honeypot field, hidden from people
            abort(400)
        try:
            submit(form.get("location", ""), form.get("observed_on", ""), form.get("species_id"),
                   form.get("species_text", ""), form.get("observer_name", ""), form.get("notes", ""),
                   request.files.get("photo"))
            done = True
        except SightingError as exc:
            error = str(exc)
    sp = None
    if form.get("species_id", "").isdigit():
        sp = db.session.get(Species, int(form["species_id"]))
    return render_template("sighting.html", locations=_locations(), form=form, error=error, done=done,
                           sp=catalogue.species_card(sp) if sp else None, today=date.today().isoformat())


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
