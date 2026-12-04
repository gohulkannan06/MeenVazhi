"""Step 10: data quality report on the loaded database.

Checks referential sanity, coverage per location and month, names, photos and licences, and the
items that still need a human (Tamil review, unverified ban dates). Writes docs/QA_REPORT.md and
exits with status 1 if any hard check fails, so it can gate a deploy.

Run: python -m pipeline.qa
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date

from sqlalchemy import func

from app import create_app
from app.extensions import db
from app.models import (FishingBanPeriod, Image, Location, Occurrence, Source, Species, SpeciesName,
                        StateLanding)
from pipeline.common import MANUAL, ROOT, read_csv

REPORT = ROOT / "docs" / "QA_REPORT.md"
MONTHS = "J F M A M J J A S O N D".split()


def run() -> tuple[list[str], list[str]]:
    """Return (markdown lines, hard failures)."""
    out, fails = [], []
    n_species = Species.query.count()
    out += [f"# MeenVazhi data QA report", "", f"Generated {date.today().isoformat()}.", ""]

    # --- hard checks -----------------------------------------------------------------------
    bad_month = Occurrence.query.filter(Occurrence.month.isnot(None),
                                        (Occurrence.month < 1) | (Occurrence.month > 12)).count()
    no_source = Occurrence.query.filter(Occurrence.source_id.is_(None)).count()
    orphan = (db.session.query(func.count(Occurrence.id))
              .outerjoin(Species, Species.id == Occurrence.species_id)
              .filter(Species.id.is_(None)).scalar())
    img_no_licence = Image.query.filter((Image.licence.is_(None)) | (Image.licence == "")).count()
    img_no_credit = Image.query.filter((Image.author.is_(None)) | (Image.author == "")).count()
    missing_files = [im.file_thumb for im in Image.query.all()
                     if im.file_thumb and not (ROOT / "app" / im.file_thumb.lstrip("/")).exists()]
    seed = {r["scientific_name"] for r in read_csv(MANUAL / "species_seed.csv")}
    in_db = {s for (s,) in db.session.query(Species.scientific_name)}
    seed_missing = sorted(seed - in_db)

    hard = [
        ("Occurrence months within 1-12", bad_month == 0, bad_month),
        ("Every occurrence cites a source", no_source == 0, no_source),
        ("No occurrences pointing at missing species", orphan == 0, orphan),
        ("Every photo has a licence", img_no_licence == 0, img_no_licence),
        ("Every photo has an author credit", img_no_credit == 0, img_no_credit),
        ("Every photo file exists on disk", not missing_files, len(missing_files)),
        ("All seed species are loaded", not seed_missing, len(seed_missing)),
    ]
    out += ["## Hard checks", "", "| Check | Result | Count |", "|---|---|---|"]
    for name, ok, n in hard:
        out.append(f"| {name} | {'PASS' if ok else '**FAIL**'} | {n} |")
        if not ok:
            fails.append(name)
    if seed_missing:
        out += ["", "Seed species not in the database: " + ", ".join(f"*{s}*" for s in seed_missing)]
    out.append("")

    # --- coverage per location ---------------------------------------------------------------
    out += ["## Coverage by location", "",
            "Months with at least one dated record are shown as the month letter; gaps as a dot.", "",
            "| Location | Species | Dated months | " + " ".join(MONTHS) + " | Evidence types |",
            "|---|---:|---:|---|---|"]
    weak = []
    for loc in Location.query.order_by(Location.latitude.desc()):
        months = {m for (m,) in db.session.query(Occurrence.month).filter(
            Occurrence.location_id == loc.id, Occurrence.month.isnot(None)).distinct()}
        n_sp = (db.session.query(func.count(func.distinct(Occurrence.species_id)))
                .filter(Occurrence.location_id == loc.id).scalar())
        ev = Counter(e for (e,) in db.session.query(Occurrence.evidence_type)
                     .filter(Occurrence.location_id == loc.id))
        strip = " ".join(MONTHS[i] if i + 1 in months else "·" for i in range(12))
        out.append(f"| {loc.name_en} | {n_sp} | {len(months)}/12 | `{strip}` | "
                   + ", ".join(f"{k} {v}" for k, v in ev.most_common()) + " |")
        if len(months) < 6 or n_sp < 20:
            weak.append(loc.name_en)
    out += ["", f"Locations needing more data (under 6 dated months or under 20 species): "
            f"{', '.join(weak) if weak else 'none'}.", ""]

    # species FishBase marks as not living in the sea: real, but from estuaries / lagoons / backwaters
    inland = [s for s in Species.query.filter(Species.waters.isnot(None)) if s.is_inland]
    inland_ids = {s.id: s for s in inland}
    out += ["## Non-marine species in the records", "",
            "FishBase lists these as fresh or brackish water only. Their records come from estuaries, lagoons or "
            "backwaters inside a location's radius. The app shows a 'backwater / fresh water' badge on them.", ""]
    for loc in Location.query.order_by(Location.latitude.desc()):
        ids = {s for (s,) in db.session.query(Occurrence.species_id).filter(Occurrence.location_id == loc.id).distinct()}
        names = sorted(inland_ids[i].scientific_name for i in ids & inland_ids.keys())
        if names:
            out.append(f"- {loc.name_en} ({len(names)}): " + ", ".join(f"*{n}*" for n in names))
    out.append("")

    # --- names and photos --------------------------------------------------------------------
    recorded = {s for (s,) in db.session.query(Occurrence.species_id).distinct()}

    def has_name(lang: str) -> set[int]:
        return {s for (s,) in db.session.query(SpeciesName.species_id).filter(SpeciesName.lang == lang)}

    ta, en = has_name("ta"), has_name("en")
    photos = {s for (s,) in db.session.query(Image.species_id).distinct()}
    licences = Counter(l for (l,) in db.session.query(Image.licence))
    rec = len(recorded) or 1
    out += ["## Names and photos (species with at least one record)", "",
            "| Item | Species | Share |", "|---|---:|---:|",
            f"| Recorded at a location | {len(recorded)} | of {n_species} in catalogue |",
            f"| With a Tamil-script name | {len(recorded & ta)} | {len(recorded & ta) / rec:.0%} |",
            f"| With an English name | {len(recorded & en)} | {len(recorded & en) / rec:.0%} |",
            f"| With a photo | {len(recorded & photos)} | {len(recorded & photos) / rec:.0%} |",
            "", "Photo licences: " + (", ".join(f"{k} {v}" for k, v in licences.most_common()) or "none") + ".",
            ""]

    # most-recorded species still lacking a Tamil name: the Tamil reviewer's to-do list
    counts = dict(db.session.query(Occurrence.species_id, func.sum(Occurrence.record_count))
                  .group_by(Occurrence.species_id).all())
    todo = sorted((recorded - ta), key=lambda s: -(counts.get(s) or 0))[:25]
    out += ["### Tamil names to add first", "",
            "The 25 most-recorded species with no Tamil-script name yet:", ""]
    for sid in todo:
        sp = db.session.get(Species, sid)
        out.append(f"- *{sp.scientific_name}* ({sp.preferred_name('en') or sp.family}): "
                   f"{int(counts.get(sid) or 0)} records")
    out.append("")

    # --- context data -----------------------------------------------------------------------
    out += ["## Context data", ""]
    for state in ("Tamil Nadu", "Puducherry"):
        years = sorted({y for (y,) in db.session.query(StateLanding.year).filter(StateLanding.state == state)})
        out.append(f"- CMFRI state landings, {state}: years {', '.join(map(str, years)) or 'none'}")
    for b in FishingBanPeriod.query.all():
        src = db.session.get(Source, b.source_id)
        out.append(f"- {b.coast} coast ban {b.start_day}/{b.start_month} to {b.end_day}/{b.end_month}, "
                   f"source {src.code if src else '?'} (confirm against the current Government Order)")
    out += ["", "## Needs a person", "",
            "- Tamil review of the names above and of `app/static/i18n/ta.json`.",
            "- Confirm fishing-ban dates and Schedule I species against current notifications.",
            "- Literature or field records for the locations listed under coverage.", ""]
    return out, fails


def main() -> None:
    app = create_app()
    with app.app_context():
        lines, fails = run()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}; hard-check failures: {len(fails)}")
    for f in fails:
        print("  FAIL:", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
