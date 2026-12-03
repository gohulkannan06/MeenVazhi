"""Step 17: load all processed/manual CSVs into the database (MySQL or the SQLite dev fallback).

Run:  python -m pipeline.load_db            # create missing tables, replace all data
The load is one transaction: any error rolls everything back.
"""
from __future__ import annotations

import datetime as dt
import sys

from app import create_app
from app.extensions import db
from app.models import (ConservationStatus, DataMeta, FishingBanPeriod, Location, Occurrence,
                        ResourceGroup, Source, Species, SpeciesName, StateLanding)
from pipeline.common import MANUAL, PROCESSED, read_csv

LOAD_ORDER_DELETE = [Occurrence, StateLanding, SpeciesName, ConservationStatus, Species,
                     ResourceGroup, FishingBanPeriod, Location, DataMeta, Source]


def taxon_group(class_name: str) -> str:
    return "shark_ray" if class_name in ("Elasmobranchii", "Holocephali") else "finfish"


def load() -> dict:
    counts = {}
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

    n_occ = 0
    for fname in ("occurrences_obis_gbif.csv",):
        path = PROCESSED / fname
        if not path.exists():
            continue
        for r in read_csv(path):
            sp = species.get(r["scientific_name"])
            if not sp:
                continue
            db.session.add(Occurrence(
                species_id=sp.id, location_id=locs[r["location_slug"]].id,
                month=int(r["month"]) if r["month"] else None, year=int(r["year"]) if r["year"] else None,
                evidence_type=r["evidence_type"], confidence=r["confidence"],
                source_id=src[r["source_code"]].id, record_count=int(r["record_count"]),
                external_ref=r.get("external_ref") or None))
            n_occ += 1
    counts["occurrences"] = n_occ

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


def main() -> None:
    app = create_app()
    with app.app_context():
        db.create_all()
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
