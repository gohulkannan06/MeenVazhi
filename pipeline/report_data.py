"""Step 11: numbers, tables and the reference list for the internship report, taken from the database.

Every figure in the report's abstract, results chapter and references should come from this file, so
the write-up never drifts from the data that is actually loaded. Re-run after every load_db.

Output: docs/REPORT_DATA.md
Run: python -m pipeline.report_data
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from sqlalchemy import func, select

from app import create_app
from app.extensions import db
from app.models import DataMeta, Image, Location, Occurrence, Source, Species, SpeciesName
from pipeline.common import ROOT

REPORT = ROOT / "docs" / "REPORT_DATA.md"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
EVIDENCE_LABEL = {
    "landing_record": "Landing-centre record (literature)",
    "literature": "Published literature",
    "occurrence_record": "Dated occurrence record (GBIF/OBIS)",
    "checklist": "Regional checklist (no month)",
    "field_observation": "Field observation / moderated sighting",
}


def used_source_ids() -> Counter:
    """How many rows in any table point at each source (occurrences, images, landings, bans, ...)."""
    uses: Counter = Counter()
    for table in db.metadata.sorted_tables:
        for col in table.columns:
            if col.name in ("source_id", "facts_source_id"):
                for sid, n in db.session.execute(
                        select(col, func.count()).where(col.isnot(None)).group_by(col)):
                    uses[sid] += n
    return uses


def reference(s: Source) -> str:
    """One APA-like reference line. A curated citation in sources.csv wins over the generated one."""
    if s.citation:
        return s.citation
    author = s.authors or s.publisher  # organisation as author when no person is named (APA style)
    parts = [author.rstrip(".") + "."] if author else []
    parts.append(f"({s.pub_year})." if s.pub_year else "(n.d.).")
    parts.append(f"*{s.title.rstrip('.')}*.")
    if s.publisher and s.publisher != author:
        parts.append(s.publisher.rstrip(".") + ".")
    if s.doi:
        parts.append(f"https://doi.org/{s.doi}")
    elif s.url:
        parts.append(s.url)
    if s.accessed_on:
        parts.append(f"Accessed {s.accessed_on.isoformat()}.")
    if s.licence:
        parts.append(f"Licence: {s.licence}.")
    return " ".join(parts)


def build() -> list[str]:
    version = db.session.get(DataMeta, "data_version")
    recorded = {s for (s,) in db.session.query(Occurrence.species_id).distinct()}
    rec = len(recorded) or 1
    ta = {s for (s,) in db.session.query(SpeciesName.species_id).filter(SpeciesName.lang == "ta")}
    photos = {s for (s,) in db.session.query(Image.species_id).distinct()}
    n_occ = Occurrence.query.count()
    n_records = int(db.session.query(func.coalesce(func.sum(Occurrence.record_count), 0)).scalar())
    locations = Location.query.filter_by(is_active=True).order_by(Location.latitude.desc()).all()
    uses = used_source_ids()

    out = ["# MeenVazhi: figures for the internship report", "",
           f"Generated {date.today().isoformat()} from data version "
           f"`{version.meta_value if version else 'unknown'}` by `python -m pipeline.report_data`.",
           "Quote these numbers, not older ones. Re-run after every data load.", "",
           "## Headline numbers (abstract)", "",
           "| Measure | Value |", "|---|---:|",
           f"| Locations covered | {len(locations)} |",
           f"| Species in the catalogue | {Species.query.count()} |",
           f"| Species with at least one location record | {len(recorded)} |",
           f"| Evidence rows (species × location × month × source) | {n_occ} |",
           f"| Underlying records summarised in those rows | {n_records} |",
           f"| Recorded species with a Tamil-script name | {len(recorded & ta)} ({len(recorded & ta) / rec:.0%}) |",
           f"| Recorded species with a licensed photo | {len(recorded & photos)} ({len(recorded & photos) / rec:.0%}) |",
           f"| Sources cited | {sum(1 for s in Source.query if uses.get(s.id))} |", ""]

    out += ["Neighbouring locations share records (each shows everything within its radius), so rows and record "
            "totals count a shared record once per location. Species counts are not affected.", ""]

    # --- evidence mix -------------------------------------------------------------------------
    ev = dict(db.session.query(Occurrence.evidence_type, func.count()).group_by(Occurrence.evidence_type).all())
    out += ["## Evidence mix", "", "| Evidence type | Rows | Share |", "|---|---:|---:|"]
    for key, label in EVIDENCE_LABEL.items():
        n = ev.get(key, 0)
        out.append(f"| {label} | {n} | {n / (n_occ or 1):.1%} |")
    out.append("")

    # --- per location -------------------------------------------------------------------------
    out += ["## Species per location", "",
            "Top species are ranked by the number of underlying records.", "",
            "| Location | State | Species | of which non-marine | Dated months | Most-recorded species |",
            "|---|---|---:|---:|---:|---|"]
    for loc in locations:
        rows = (db.session.query(Occurrence.species_id, func.sum(Occurrence.record_count))
                .filter(Occurrence.location_id == loc.id).group_by(Occurrence.species_id)
                .order_by(func.sum(Occurrence.record_count).desc()).all())
        months = {m for (m,) in db.session.query(Occurrence.month).filter(
            Occurrence.location_id == loc.id, Occurrence.month.isnot(None)).distinct()}
        inland = sum(1 for sid, _ in rows if db.session.get(Species, sid).is_inland)
        top = []
        for sid, _ in rows[:5]:
            sp = db.session.get(Species, sid)
            name = sp.preferred_name("en")
            top.append(f"*{sp.scientific_name}*" + (f" ({name})" if name else ""))
        out.append(f"| {loc.name_en} | {loc.state} | {len(rows)} | {inland} | {len(months)}/12 | {'; '.join(top) or '—'} |")
    out.append("")

    # --- seasonality across the coast ----------------------------------------------------------
    by_month = defaultdict(set)
    for sid, m in db.session.query(Occurrence.species_id, Occurrence.month).filter(Occurrence.month.isnot(None)):
        by_month[m].add(sid)
    rows_month = dict(db.session.query(Occurrence.month, func.count()).filter(Occurrence.month.isnot(None))
                      .group_by(Occurrence.month).all())
    out += ["## Records by month (all locations)", "",
            "Uneven months mostly reflect when surveys and uploads happened, not fish abundance. "
            "Say so in the report.", "",
            "| Month | Evidence rows | Distinct species |", "|---|---:|---:|"]
    for i, name in enumerate(MONTHS, 1):
        out.append(f"| {name} | {rows_month.get(i, 0)} | {len(by_month[i])} |")
    out.append("")

    # --- references ---------------------------------------------------------------------------
    used = sorted((s for s in Source.query if uses.get(s.id)), key=lambda s: (s.title or "").lower())
    unused = sorted((s.code for s in Source.query if not uses.get(s.id)))
    out += ["## References", "",
            "Sources that at least one loaded row points to, generated from `data/manual/sources.csv`. "
            "Check each against the original before submitting.", ""]
    out += [f"{i}. {reference(s)}" for i, s in enumerate(used, 1)]
    out += ["", f"Listed in sources.csv but not yet cited by any row: {', '.join(unused) or 'none'}.", ""]
    return out


def main() -> None:
    app = create_app()
    with app.app_context():
        lines = build()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
