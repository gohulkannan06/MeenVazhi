"""Admin panel: login, dashboard, sightings moderation, literature CSV import."""
from __future__ import annotations

import csv
import io
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request,
                   send_from_directory, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func
from werkzeug.security import check_password_hash

from ..extensions import db, limiter, login_manager
from ..models import Admin, Location, Occurrence, Sighting, Source, Species
from ..security import csrf_protect
from ..services import catalogue
from ..services import sightings as svc
from ..services.search import search

bp = Blueprint("admin", __name__, url_prefix="/admin")


@login_manager.user_loader
def _load_admin(admin_id: str):
    return db.session.get(Admin, int(admin_id))


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
@csrf_protect
def login():
    if request.method == "POST":
        admin = Admin.query.filter_by(username=request.form.get("username", "").strip()).first()
        if admin and check_password_hash(admin.password_hash, request.form.get("password", "")):
            login_user(admin)
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/admin") else url_for("admin.dashboard"))
        flash("Wrong username or password.", "danger")
    return render_template("admin/login.html")


@bp.post("/logout")
@login_required
@csrf_protect
def logout():
    logout_user()
    return redirect(url_for("web.index"))


@bp.get("/")
@login_required
def dashboard():
    by_status = dict(db.session.query(Sighting.status, func.count()).group_by(Sighting.status).all())
    evidence = dict(db.session.query(Occurrence.evidence_type, func.count()).group_by(Occurrence.evidence_type).all())
    return render_template("admin/dashboard.html", meta=catalogue.meta(), by_status=by_status,
                           evidence=evidence)


@bp.get("/sightings")
@login_required
def sightings():
    status = request.args.get("status", "pending")
    if status not in ("pending", "approved", "rejected"):
        abort(404)
    rows = Sighting.query.filter_by(status=status).order_by(Sighting.created_at.desc()).limit(200).all()
    locs = {l.id: l for l in Location.query.all()}
    guesses = {}
    for s in rows:
        if s.species_id is None and s.species_text:
            guesses[s.id] = [db.session.get(Species, h["species_id"]) for h in search(s.species_text, limit=5)]
    return render_template("admin/sightings.html", rows=rows, status=status, locs=locs, guesses=guesses)


@bp.post("/sightings/<int:sid>/<action>")
@login_required
@csrf_protect
def moderate(sid: int, action: str):
    s = db.session.get(Sighting, sid) or abort(404)
    try:
        if action == "approve":
            species_id = request.form.get("species_id", type=int)
            if species_id and db.session.get(Species, species_id) is None:
                raise svc.SightingError("Unknown species.")
            svc.approve(s, current_user.id, species_id)
            flash(f"Sighting #{sid} approved and added as a field observation.", "success")
        elif action == "reject":
            svc.reject(s, current_user.id)
            flash(f"Sighting #{sid} rejected.", "secondary")
        else:
            abort(404)
    except svc.SightingError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    return redirect(url_for("admin.sightings", status=request.args.get("status", "pending")))


@bp.get("/sightings/<int:sid>/photo")
@login_required
def sighting_photo(sid: int):
    s = db.session.get(Sighting, sid) or abort(404)
    if not s.photo_path:
        abort(404)
    return send_from_directory(Path(current_app.config["UPLOAD_DIR"]), s.photo_path)


@bp.route("/import", methods=["GET", "POST"])
@login_required
@csrf_protect
def import_records():
    """Upload rows in the literature_records.csv layout; valid rows are appended and loaded at once."""
    from pipeline.literature import COLUMNS, INPUT, validate

    result = None
    if request.method == "POST":
        upload = request.files.get("file")
        if not upload or not upload.filename.lower().endswith(".csv"):
            flash("Choose a .csv file.", "danger")
            return redirect(url_for("admin.import_records"))
        text = upload.read().decode("utf-8-sig", errors="replace")
        rows = list(csv.DictReader(io.StringIO(text)))
        missing = [c for c in ("source_code", "scientific_name", "location_slug", "page_ref")
                   if rows and c not in rows[0]]
        if not rows or missing:
            flash("The file is empty or lacks columns: " + ", ".join(missing or COLUMNS), "danger")
            return redirect(url_for("admin.import_records"))
        good, errors = validate(rows)
        result = {"total": len(rows), "good": len(good), "errors": errors, "saved": False}
        if not errors:
            new_file = not INPUT.exists() or INPUT.stat().st_size == 0
            with INPUT.open("a", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
                if new_file:
                    w.writeheader()
                for r in rows:
                    w.writerow({k: (r.get(k) or "").strip() for k in COLUMNS})
            species = {s.scientific_name: s.id for s in Species.query.all()}
            locs = {l.slug: l.id for l in Location.query.all()}
            srcs = {s.code: s.id for s in Source.query.all()}
            n = 0
            for g in good:
                if g["scientific_name"] not in species or g["source_code"] not in srcs:
                    continue  # source added to sources.csv but database not reloaded yet
                db.session.add(Occurrence(
                    species_id=species[g["scientific_name"]], location_id=locs[g["location_slug"]],
                    month=int(g["month"]) if g["month"] else None, year=int(g["year"]) if g["year"] else None,
                    evidence_type=g["evidence_type"], confidence=g["confidence"],
                    source_id=srcs[g["source_code"]], record_count=1, external_ref=g["external_ref"],
                    quantity_kg=g["quantity_kg"] or None, notes=g["notes"] or None))
                n += 1
            svc.bump_data_version()
            db.session.commit()
            result |= {"saved": True, "loaded": n}
    return render_template("admin/import.html", result=result)
