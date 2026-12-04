"""SQLAlchemy models. Mirrors db/schema.sql (MySQL 8); also runs on SQLite for development."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Enum, UniqueConstraint

from flask_login import UserMixin

from .extensions import db

EVIDENCE_TYPES = ("landing_record", "literature", "occurrence_record", "checklist", "field_observation")
CONFIDENCE = ("high", "medium", "low")

# SMALLINT in MySQL (matches db/schema.sql); INTEGER in SQLite so primary keys auto-increment.
def _now() -> datetime:
    return datetime.now(timezone.utc)


SmallId = db.SmallInteger().with_variant(db.Integer(), "sqlite")


class Source(db.Model):
    __tablename__ = "sources"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False)
    title = db.Column(db.String(500), nullable=False)
    authors = db.Column(db.String(500))
    publisher = db.Column(db.String(200))
    pub_year = db.Column(db.SmallInteger)
    url = db.Column(db.String(1000))
    doi = db.Column(db.String(200))
    source_type = db.Column(Enum("publication", "dataset", "api", "checklist", "field", "expert",
                                 "government", name="source_type"), nullable=False)
    licence = db.Column(db.String(100))
    citation = db.Column(db.Text)
    accessed_on = db.Column(db.Date)
    notes = db.Column(db.Text)

    def to_dict(self) -> dict:
        return {"id": self.id, "code": self.code, "title": self.title, "authors": self.authors,
                "publisher": self.publisher, "year": self.pub_year, "url": self.url,
                "type": self.source_type, "licence": self.licence}


class Location(db.Model):
    __tablename__ = "locations"
    id = db.Column(SmallId, primary_key=True)
    slug = db.Column(db.String(60), unique=True, nullable=False)
    name_en = db.Column(db.String(120), nullable=False)
    name_ta = db.Column(db.String(120))
    district = db.Column(db.String(80), nullable=False)
    state = db.Column(Enum("Tamil Nadu", "Puducherry", name="state"), nullable=False)
    coast = db.Column(Enum("East", "West", name="coast"), nullable=False, default="East")
    incois_sector = db.Column(db.String(40))
    location_type = db.Column(Enum("fishing_harbour", "landing_centre", "region", name="location_type"),
                              nullable=False)
    latitude = db.Column(db.Numeric(9, 6), nullable=False)
    longitude = db.Column(db.Numeric(9, 6), nullable=False)
    radius_km = db.Column(db.Numeric(5, 1), nullable=False, default=25.0)
    description_en = db.Column(db.Text)
    description_ta = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {"id": self.id, "slug": self.slug, "name_en": self.name_en, "name_ta": self.name_ta,
                "district": self.district, "state": self.state, "coast": self.coast,
                "type": self.location_type, "lat": float(self.latitude), "lon": float(self.longitude),
                "radius_km": float(self.radius_km)}


class ResourceGroup(db.Model):
    __tablename__ = "resource_groups"
    id = db.Column(SmallId, primary_key=True)
    cmfri_no = db.Column(db.SmallInteger)
    name = db.Column(db.String(80), unique=True, nullable=False)
    parent_id = db.Column(SmallId, db.ForeignKey("resource_groups.id"))
    assemblage = db.Column(Enum("Pelagic", "Demersal", "Crustacea", "Mollusca", "Other", name="assemblage"))
    parent = db.relationship("ResourceGroup", remote_side=[id])


class Species(db.Model):
    __tablename__ = "species"
    id = db.Column(db.Integer, primary_key=True)
    scientific_name = db.Column(db.String(150), unique=True, nullable=False)
    authority = db.Column(db.String(150))
    aphia_id = db.Column(db.Integer, unique=True)
    fishbase_spec_code = db.Column(db.Integer)
    gbif_taxon_key = db.Column(db.Integer)
    family = db.Column(db.String(80), index=True)
    order_name = db.Column(db.String(80))
    taxon_group = db.Column(Enum("finfish", "shark_ray", "crustacean", "cephalopod", "other",
                                 name="taxon_group"), nullable=False, default="finfish")
    resource_group_id = db.Column(SmallId, db.ForeignKey("resource_groups.id"))
    max_length_cm = db.Column(db.Numeric(6, 1))
    depth_min_m = db.Column(db.SmallInteger)
    depth_max_m = db.Column(db.SmallInteger)
    habitat = db.Column(db.String(60))
    identifying_features_en = db.Column(db.Text)
    identifying_features_ta = db.Column(db.Text)
    body_shape = db.Column(db.String(30))
    waters = db.Column(db.String(30))  # subset of fresh,brackish,marine (FishBase)
    dominant_colour = db.Column(db.String(30))
    has_spots_or_bars = db.Column(db.Boolean)
    fishery_importance = db.Column(db.String(60))
    facts_source_id = db.Column(db.Integer, db.ForeignKey("sources.id"))
    created_at = db.Column(db.DateTime, default=_now)
    updated_at = db.Column(db.DateTime, default=_now, onupdate=_now)

    resource_group = db.relationship("ResourceGroup")
    names = db.relationship("SpeciesName", backref="species", cascade="all, delete-orphan")
    images = db.relationship("Image", backref="species", cascade="all, delete-orphan")
    conservation = db.relationship("ConservationStatus", uselist=False, backref="species",
                                   cascade="all, delete-orphan")

    def preferred_name(self, lang: str) -> str | None:
        best = None
        for n in self.names:
            if n.lang == lang:
                if n.is_preferred:
                    return n.name
                best = best or n.name
        return best

    def primary_image(self) -> "Image | None":
        for im in self.images:
            if im.is_primary:
                return im
        return self.images[0] if self.images else None

    @property
    def is_inland(self) -> bool:
        """Known not to live in the sea: records at a harbour come from an estuary, lagoon or backwater."""
        return bool(self.waters) and "marine" not in self.waters.split(",")

    @property
    def is_protected(self) -> bool:
        return bool(self.conservation and self.conservation.wpa_schedule == "I")


class SpeciesName(db.Model):
    __tablename__ = "species_names"
    __table_args__ = (UniqueConstraint("species_id", "lang", "name", name="uq_sn"),)
    id = db.Column(db.Integer, primary_key=True)
    species_id = db.Column(db.Integer, db.ForeignKey("species.id", ondelete="CASCADE"), nullable=False)
    lang = db.Column(Enum("ta", "en", "ta_latn", "ml", "te", "other", name="lang"), nullable=False)
    name = db.Column(db.String(150), nullable=False, index=True)
    is_preferred = db.Column(db.Boolean, nullable=False, default=False)
    region_note = db.Column(db.String(120))
    field_verified = db.Column(db.Boolean, nullable=False, default=False)
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"))


class Occurrence(db.Model):
    __tablename__ = "occurrences"
    __table_args__ = (
        CheckConstraint("month IS NULL OR (month BETWEEN 1 AND 12)", name="chk_month"),
        db.Index("idx_oc_loc_month", "location_id", "month"),
    )
    id = db.Column(db.Integer, primary_key=True)
    species_id = db.Column(db.Integer, db.ForeignKey("species.id"), nullable=False, index=True)
    location_id = db.Column(SmallId, db.ForeignKey("locations.id"), nullable=False)
    month = db.Column(db.SmallInteger)
    year = db.Column(db.SmallInteger)
    evidence_type = db.Column(Enum(*EVIDENCE_TYPES, name="evidence_type"), nullable=False)
    confidence = db.Column(Enum(*CONFIDENCE, name="confidence"), nullable=False, default="medium")
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"), nullable=False)
    external_ref = db.Column(db.String(120))
    record_count = db.Column(db.Integer, nullable=False, default=1)
    quantity_kg = db.Column(db.Numeric(12, 2))
    notes = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=_now)

    species = db.relationship("Species")
    location = db.relationship("Location")
    source = db.relationship("Source")


class StateLanding(db.Model):
    __tablename__ = "state_landings"
    id = db.Column(db.Integer, primary_key=True)
    state = db.Column(Enum("Tamil Nadu", "Puducherry", name="state"), nullable=False)
    year = db.Column(db.SmallInteger, nullable=False)
    quarter = db.Column(db.SmallInteger)
    month = db.Column(db.SmallInteger)
    resource_group_id = db.Column(SmallId, db.ForeignKey("resource_groups.id"))
    landings_tonnes = db.Column(db.Numeric(12, 1), nullable=False)
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"), nullable=False)
    resource_group = db.relationship("ResourceGroup")
    source = db.relationship("Source")


class Image(db.Model):
    __tablename__ = "images"
    id = db.Column(db.Integer, primary_key=True)
    species_id = db.Column(db.Integer, db.ForeignKey("species.id", ondelete="CASCADE"), nullable=False)
    file_thumb = db.Column(db.String(255), nullable=False)
    file_medium = db.Column(db.String(255), nullable=False)
    original_url = db.Column(db.String(1000))
    author = db.Column(db.String(200), nullable=False)
    licence = db.Column(db.String(60), nullable=False)
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"))
    is_primary = db.Column(db.Boolean, nullable=False, default=False)


class ConservationStatus(db.Model):
    __tablename__ = "conservation_status"
    species_id = db.Column(db.Integer, db.ForeignKey("species.id", ondelete="CASCADE"), primary_key=True)
    iucn_category = db.Column(Enum("NE", "DD", "LC", "NT", "VU", "EN", "CR", "EW", "EX", name="iucn"),
                              default="NE")
    iucn_year = db.Column(db.SmallInteger)
    wpa_schedule = db.Column(Enum("I", "II", "none", name="wpa"), nullable=False, default="none")
    note_en = db.Column(db.String(500))
    note_ta = db.Column(db.String(500))
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"))


class FishingBanPeriod(db.Model):
    __tablename__ = "fishing_ban_periods"
    id = db.Column(SmallId, primary_key=True)
    coast = db.Column(Enum("East", "West", name="coast"), nullable=False)
    start_month = db.Column(db.SmallInteger, nullable=False)
    start_day = db.Column(db.SmallInteger, nullable=False)
    end_month = db.Column(db.SmallInteger, nullable=False)
    end_day = db.Column(db.SmallInteger, nullable=False)
    applies_to = db.Column(db.String(200))
    source_id = db.Column(db.Integer, db.ForeignKey("sources.id"), nullable=False)

    def covers_month(self, month: int) -> bool:
        """True if any day of `month` falls inside the ban window (handles year wrap)."""
        if self.start_month <= self.end_month:
            return self.start_month <= month <= self.end_month
        return month >= self.start_month or month <= self.end_month


class Sighting(db.Model):
    __tablename__ = "sightings"
    id = db.Column(db.Integer, primary_key=True)
    species_id = db.Column(db.Integer, db.ForeignKey("species.id"))
    species_text = db.Column(db.String(150))
    location_id = db.Column(SmallId, db.ForeignKey("locations.id"), nullable=False)
    observed_on = db.Column(db.Date, nullable=False)
    photo_path = db.Column(db.String(255))
    observer_name = db.Column(db.String(100))
    notes = db.Column(db.String(500))
    status = db.Column(Enum("pending", "approved", "rejected", name="sighting_status"),
                       nullable=False, default="pending")
    reviewed_by = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=_now)


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(60), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=_now)


class DataMeta(db.Model):
    __tablename__ = "data_meta"
    meta_key = db.Column(db.String(60), primary_key=True)
    meta_value = db.Column(db.String(255), nullable=False)
