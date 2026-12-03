"""Community sightings: submit, moderate, and turn approved ones into field-observation evidence."""
from __future__ import annotations

import datetime as dt
import uuid
from io import BytesIO
from pathlib import Path

from flask import current_app
from PIL import Image as PILImage, UnidentifiedImageError

from ..extensions import db
from ..models import DataMeta, Location, Occurrence, Sighting, Source, Species

SOURCE_CODE = "COMMUNITY_SIGHTINGS"
MAX_PHOTO_PX = 1600


class SightingError(ValueError):
    pass


def save_photo(file_storage) -> str | None:
    """Re-encode an uploaded photo as WebP. Re-encoding drops EXIF, including any GPS position."""
    if not file_storage or not file_storage.filename:
        return None
    try:
        im = PILImage.open(BytesIO(file_storage.read()))
        im.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise SightingError("photo_invalid") from exc
    im = im.convert("RGB")
    im.thumbnail((MAX_PHOTO_PX, MAX_PHOTO_PX))
    folder = Path(current_app.config["UPLOAD_DIR"]) / "sightings"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.webp"
    im.save(folder / name, "WEBP", quality=80)
    return f"sightings/{name}"


def submit(location_slug: str, observed_on: str, species_id: str | None, species_text: str,
           observer_name: str, notes: str, photo=None) -> Sighting:
    loc = Location.query.filter_by(slug=location_slug, is_active=True).first()
    if loc is None:
        raise SightingError("sighting_need_location")
    try:
        day = dt.date.fromisoformat(observed_on)
    except ValueError as exc:
        raise SightingError("sighting_need_date") from exc
    if day > dt.date.today() or day.year < 2000:
        raise SightingError("sighting_need_date")
    sp = db.session.get(Species, int(species_id)) if species_id and species_id.isdigit() else None
    species_text = (species_text or "").strip()[:150]
    if sp is None and not species_text:
        raise SightingError("sighting_need_species")
    s = Sighting(location_id=loc.id, observed_on=day, species_id=sp.id if sp else None,
                 species_text=species_text or None, observer_name=(observer_name or "").strip()[:100] or None,
                 notes=(notes or "").strip()[:500] or None, photo_path=save_photo(photo))
    db.session.add(s)
    db.session.commit()
    return s


def _source() -> Source:
    src = Source.query.filter_by(code=SOURCE_CODE).first()
    if src is None:  # normally loaded from sources.csv; created here so approval never fails
        src = Source(code=SOURCE_CODE, title="MeenVazhi community sightings (moderated)", source_type="field")
        db.session.add(src)
        db.session.flush()
    return src


def occurrence_for(s: Sighting, source_id: int) -> Occurrence:
    return Occurrence(species_id=s.species_id, location_id=s.location_id, month=s.observed_on.month,
                      year=s.observed_on.year, evidence_type="field_observation", confidence="low",
                      source_id=source_id, record_count=1, external_ref=f"sighting:{s.id}")


def bump_data_version() -> str:
    """New data version so installed apps see that their offline packs are out of date."""
    today = dt.date.today().strftime("%Y%m%d")
    row = db.session.get(DataMeta, "data_version")
    n = 1
    if row and row.meta_value.startswith(today + "."):
        n = int(row.meta_value.split(".")[1]) + 1
    value = f"{today}.{n}"
    if row:
        row.meta_value = value
    else:
        db.session.add(DataMeta(meta_key="data_version", meta_value=value))
    last = db.session.get(DataMeta, "last_updated")
    if last:
        last.meta_value = dt.date.today().isoformat()
    return value


def approve(s: Sighting, admin_id: int, species_id: int | None = None) -> None:
    if species_id:
        s.species_id = species_id
    if not s.species_id:
        raise SightingError("Choose the species before approving.")
    Occurrence.query.filter_by(external_ref=f"sighting:{s.id}").delete()
    db.session.add(occurrence_for(s, _source().id))
    s.status, s.reviewed_by = "approved", admin_id
    bump_data_version()
    db.session.commit()


def reject(s: Sighting, admin_id: int) -> None:
    removed = Occurrence.query.filter_by(external_ref=f"sighting:{s.id}").delete()
    s.status, s.reviewed_by = "rejected", admin_id
    if removed:
        bump_data_version()
    db.session.commit()
