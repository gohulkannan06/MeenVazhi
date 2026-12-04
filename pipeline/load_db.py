"""Step 17: load all processed/manual CSVs into the database (MySQL or the SQLite dev fallback).

Run:  python -m pipeline.load_db            # create missing tables, replace all data
The load is one transaction: any error rolls everything back.
"""
from __future__ import annotations

import datetime as dt
import sys

from sqlalchemy import inspect, text

from app import create_app
from app.extensions import db
from app.models import (ConservationStatus, DataMeta, FishingBanPeriod, Image, Location, Occurrence,
                        ResourceGroup, Sighting, Source, Species, SpeciesName, StateLanding)
from pipeline.common import MANUAL, PROCESSED, read_csv
from pipeline.literature import INPUT as LIT_INPUT
from pipeline.literature import validate as validate_literature

LOAD_ORDER_DELETE = [Occurrence, StateLanding, Image, SpeciesName, ConservationStatus, Species,
                     ResourceGroup, FishingBanPeriod, Location, DataMeta, Source]


def taxon_group(class_name: str) -> str:
    return "shark_ray" if class_name in ("Elasmobranchii", "Holocephali") else "finfish"


def _stash_sightings() -> list[dict]:
    """Sightings are user data: remember them by stable keys before the catalogue is rebuilt."""
    rows = []
    for s in Sighting.query.all():
        sp = db.session.get(Species, s.species_id) if s.species_id else None
        loc = db.session.get(Location, s.location_id)
        rows.append({c.name: getattr(s, c.name) for c in Sighting.__table__.columns}
                    | {"_sci": sp.scientific_name if sp else None, "_slug": loc.slug if loc else None})
    db.session.query(Sighting).delete()
    return rows


def load() -> dict:
    counts = {}
    stashed = _stash_sightings()
    for model in LOAD_ORDER_DELETE:
        db.session.query(model).delete()

    src = {}
    for r in read_csv(MANUAL / "sources.csv"):
        s = Source(code=r["code"], title=r["title"], authors=r["authors"] or None,
                   publisher=r["publisher"] or None, pub_year=int(r["pub_year"]) if r["pub_year"] else None,
                   url=r["url"] or None, source_type=r["source_type"], licence=r["licence"] or None,
                   accessed_on=dt.date.fromisoformat(r["accessed_on"]) if r["accessed_on"] else None)
        db.session.add(s)
        src[r["code"]] = s
    db.session.flush()
    counts["sources"] = len(src)

    locs = {}
    for r in read_csv(MANUAL / "locations.csv"):
        loc = Location(slug=r["slug"], name_en=r["name_en"], name_ta=r["name_ta"], district=r["district"],
                       state=r["state"], coast=r["coast"], location_type=r["location_type"],
                       latitude=r["latitude"], longitude=r["longitude"], radius_km=r["radius_km"],
                       incois_sector=r["incois_sector"] or None)
        db.session.add(loc)
        locs[r["slug"]] = loc
    counts["locations"] = len(locs)

    groups = {}
    rg_rows = read_csv(MANUAL / "cmfri_resource_groups.csv")
    for r in rg_rows:
        g = ResourceGroup(cmfri_no=int(r["cmfri_no"]), name=r["name"], assemblage=r["assemblage"] or None)
        db.session.add(g)
        groups[r["name"]] = g
    db.session.flush()
    for r in rg_rows:
        if r["parent"]:
            groups[r["name"]].parent_id = groups[r["parent"]].id
    counts["resource_groups"] = len(groups)

    landing_rows = read_csv(PROCESSED / "state_landings.csv")
    for r in landing_rows:
        db.session.add(StateLanding(
            state=r["state"], year=int(r["year"]), quarter=int(r["quarter"]) if r["quarter"] else None,
            resource_group_id=groups[r["resource_group"]].id if r["resource_group"] else None,
            landings_tonnes=r["landings_tonnes"], source_id=src[r["source_code"]].id))
    counts["state_landings"] = len(landing_rows)

    seed = {r["scientific_name"]: r for r in read_csv(MANUAL / "species_seed.csv")}
    name_map = {}
    try:
        name_map = {r["input_name"]: r["accepted_name"] for r in read_csv(PROCESSED.parent / "interim" / "name_map.csv")}
    except FileNotFoundError:
        pass
    seed_by_accepted = {name_map.get(n, n): row for n, row in seed.items()}

    species = {}
    for r in read_csv(PROCESSED / "species.csv"):
        s_seed = seed_by_accepted.get(r["scientific_name"])
        sp = Species(scientific_name=r["scientific_name"], authority=r["authority"] or None,
                     aphia_id=int(r["aphia_id"]), family=r["family"] or None, order_name=r["order_name"] or None,
                     taxon_group=taxon_group(r["class_name"]), facts_source_id=src["WORMS"].id,
                     resource_group_id=groups[s_seed["resource_group"]].id if s_seed else None)
        db.session.add(sp)
        species[r["scientific_name"]] = sp
        if s_seed:
            if s_seed["english_name"]:
                sp.names.append(SpeciesName(lang="en", name=s_seed["english_name"], is_preferred=True,
                                            source_id=src["TEAM_SEED"].id))
            if s_seed["tamil_name"]:
                sp.names.append(SpeciesName(lang="ta", name=s_seed["tamil_name"], is_preferred=True,
                                            source_id=src["TEAM_SEED"].id, field_verified=False))
            if s_seed["tamil_latn"]:
                sp.names.append(SpeciesName(lang="ta_latn", name=s_seed["tamil_latn"], is_preferred=True,
                                            source_id=src["TEAM_SEED"].id, field_verified=False))
            hint = s_seed["is_protected_hint"]
            if hint.startswith("WPA Schedule I"):
                sp.conservation = ConservationStatus(
                    wpa_schedule="I", source_id=src["WPA_1972"].id,
                    note_en="Protected under Schedule I of the Wildlife (Protection) Act, 1972. "
                            "Do not catch, keep or sell." + (" (listing to be verified)" if "verify" in hint else ""),
                    note_ta="வனவிலங்கு (பாதுகாப்பு) சட்டம் 1972, அட்டவணை I-இன் கீழ் பாதுகாக்கப்பட்ட இனம். "
                            "பிடிக்கவோ, வைத்திருக்கவோ, விற்கவோ கூடாது.")
    db.session.flush()
    counts["species"] = len(species)

    iucn_path = PROCESSED / "species_iucn.csv"
    n_iucn = 0
    if iucn_path.exists() and "IUCN_REDLIST" in src:
        for r in read_csv(iucn_path):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            cons = sp.conservation or ConservationStatus(wpa_schedule="none", source_id=src["IUCN_REDLIST"].id)
            cons.iucn_category = r["iucn_category"]
            cons.iucn_year = int(r["iucn_year"]) if r["iucn_year"] else None
            sp.conservation = cons
            n_iucn += 1
    counts["iucn"] = n_iucn

    # FishBase facts and names (seed names stay preferred; FishBase names are alternatives).
    facts_path = PROCESSED / "species_facts.csv"
    if facts_path.exists():
        for r in read_csv(facts_path):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            sp.fishbase_spec_code = int(r["fishbase_spec_code"])
            sp.max_length_cm = r["max_length_cm"] or None
            sp.depth_min_m = int(r["depth_min_m"]) if r["depth_min_m"] else None
            sp.depth_max_m = int(r["depth_max_m"]) if r["depth_max_m"] else None
            sp.habitat = r["habitat"] or None
            sp.fishery_importance = r["fishery_importance"][:60] or None
            sp.body_shape = r.get("body_shape") or None
            sp.waters = r.get("waters") or None
    names_path = PROCESSED / "species_names_fishbase.csv"
    n_fb_names = 0
    if names_path.exists():
        for r in read_csv(names_path):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            existing = {(n.lang, n.name.lower()) for n in sp.names}
            if (r["lang"], r["name"].lower()) in existing:
                continue
            has_preferred = any(n.lang == r["lang"] and n.is_preferred for n in sp.names)
            sp.names.append(SpeciesName(lang=r["lang"], name=r["name"][:150],
                                        is_preferred=bool(int(r["is_preferred"])) and not has_preferred,
                                        region_note=r["region_note"] or None, source_id=src["FISHBASE"].id))
            n_fb_names += 1
    db.session.flush()
    counts["fishbase_names"] = n_fb_names

    n_img = 0
    images_path = PROCESSED / "images.csv"
    if images_path.exists():
        for r in read_csv(images_path):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            sp.images.append(Image(file_thumb=r["file_thumb"], file_medium=r["file_medium"],
                                   original_url=r["original_url"], author=r["author"], licence=r["licence"],
                                   source_id=src[r["source_code"]].id, is_primary=not sp.images))
            n_img += 1
    counts["images"] = n_img

    n_occ = 0
    lit_rows = []
    if LIT_INPUT.exists():
        lit_rows, lit_errors = validate_literature(read_csv(LIT_INPUT))
        for e in lit_errors:
            print("  literature_records.csv skipped", e)
    for fname in ("occurrences_obis_gbif.csv", "literature_records.csv"):
        path = PROCESSED / fname
        if fname == "occurrences_obis_gbif.csv" and not path.exists():
            continue
        for r in (read_csv(path) if fname.startswith("occurrences") else lit_rows):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            db.session.add(Occurrence(
                species_id=sp.id, location_id=locs[r["location_slug"]].id,
                month=int(r["month"]) if r["month"] else None, year=int(r["year"]) if r["year"] else None,
                evidence_type=r["evidence_type"], confidence=r["confidence"],
                source_id=src[r["source_code"]].id, record_count=int(r["record_count"]),
                external_ref=r.get("external_ref") or None,
                quantity_kg=r.get("quantity_kg") or None, notes=r.get("notes") or None))
            n_occ += 1
    counts["occurrences"] = n_occ
    db.session.flush()

    n_sight = 0
    for row in stashed:
        loc = locs.get(row.pop("_slug"))
        sci = row.pop("_sci")
        if loc is None:
            print(f"  sighting {row['id']} dropped: its location no longer exists")
            continue
        row["location_id"] = loc.id
        row["species_id"] = species[sci].id if sci in species else None
        s = Sighting(**row)
        db.session.add(s)
        n_sight += 1
        if s.status == "approved" and s.species_id:
            db.session.add(Occurrence(species_id=s.species_id, location_id=loc.id, month=s.observed_on.month,
                                      year=s.observed_on.year, evidence_type="field_observation",
                                      confidence="low", source_id=src["COMMUNITY_SIGHTINGS"].id,
                                      record_count=1, external_ref=f"sighting:{s.id}"))
    counts["sightings kept"] = n_sight

    for r in read_csv(MANUAL / "fishing_ban_periods.csv"):
        db.session.add(FishingBanPeriod(coast=r["coast"], start_month=int(r["start_month"]),
                                        start_day=int(r["start_day"]), end_month=int(r["end_month"]),
                                        end_day=int(r["end_day"]), applies_to=r["applies_to"],
                                        source_id=src[r["source_code"]].id))

    today = dt.date.today()
    version = today.strftime("%Y%m%d") + ".1"
    db.session.add(DataMeta(meta_key="data_version", meta_value=version))
    db.session.add(DataMeta(meta_key="last_updated", meta_value=today.isoformat()))
    counts["data_version"] = version
    return counts


def add_missing_columns() -> list[str]:
    """create_all() never alters existing tables. Add new nullable model columns so that
    `git pull` + load_db works on an existing database (SQLite or MySQL) without migrations."""
    insp = inspect(db.engine)
    added = []
    for table in db.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name not in have and col.nullable and not col.primary_key:
                ddl = col.type.compile(dialect=db.engine.dialect)
                with db.engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl}"))
                added.append(f"{table.name}.{col.name}")
    return added


def main() -> None:
    app = create_app()
    with app.app_context():
        db.create_all()
        for c in add_missing_columns():
            print(f"added column {c}")
        try:
            counts = load()
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
    for k, v in counts.items():
        print(f"{k:16s} {v}")


if __name__ == "__main__":
    sys.exit(main())
