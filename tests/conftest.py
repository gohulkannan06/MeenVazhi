import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import (ConservationStatus, FishingBanPeriod, Location, Occurrence, ResourceGroup,
                        Source, Species, SpeciesName, StateLanding)
from app.services.search import reset_index


def _seed():
    src = Source(code="TEST_SRC", title="Test source", source_type="dataset")
    ban_src = Source(code="TEST_BAN", title="Ban GO", source_type="government")
    db.session.add_all([src, ban_src])
    db.session.flush()

    kar = Location(slug="karaikal", name_en="Karaikal FH", name_ta="காரைக்கால்", district="Karaikal",
                   state="Puducherry", coast="East", location_type="fishing_harbour",
                   latitude=10.91, longitude=79.8475, radius_km=25)
    col = Location(slug="colachel", name_en="Colachel FH", name_ta="குளச்சல்", district="Kanyakumari",
                   state="Tamil Nadu", coast="West", location_type="fishing_harbour",
                   latitude=8.1753, longitude=77.2519, radius_km=20)
    seer = ResourceGroup(cmfri_no=49, name="S. commersoni", assemblage="Pelagic")
    db.session.add_all([kar, col, seer])
    db.session.flush()

    vanjiram = Species(scientific_name="Scomberomorus commerson", aphia_id=127026, family="Scombridae",
                       resource_group_id=seer.id, taxon_group="finfish", order_name="Scombriformes",
                       body_shape="fusiform", max_length_cm=240, habitat="reef-associated")
    vanjiram.names = [SpeciesName(lang="en", name="Narrow-barred Spanish mackerel", is_preferred=True),
                      SpeciesName(lang="ta", name="வஞ்சிரம்", is_preferred=True),
                      SpeciesName(lang="ta_latn", name="Vanjiram", is_preferred=True)]
    whale = Species(scientific_name="Rhincodon typus", aphia_id=105847, family="Rhincodontidae",
                    taxon_group="shark_ray", order_name="Orectolobiformes", max_length_cm=2000,
                    habitat="pelagic-oceanic")
    whale.names = [SpeciesName(lang="en", name="Whale shark", is_preferred=True)]
    whale.conservation = ConservationStatus(wpa_schedule="I", note_en="Protected")
    db.session.add_all([vanjiram, whale])
    db.session.flush()

    db.session.add_all([
        Occurrence(species_id=vanjiram.id, location_id=kar.id, month=8, year=2019,
                   evidence_type="occurrence_record", source_id=src.id, record_count=3),
        Occurrence(species_id=vanjiram.id, location_id=kar.id, month=8, year=2021,
                   evidence_type="literature", confidence="high", source_id=src.id),
        Occurrence(species_id=whale.id, location_id=kar.id, month=None,
                   evidence_type="checklist", source_id=src.id),
        StateLanding(state="Tamil Nadu", year=2018, resource_group_id=seer.id, landings_tonnes=5612,
                     source_id=src.id),
        FishingBanPeriod(coast="East", start_month=4, start_day=15, end_month=6, end_day=14,
                         source_id=ban_src.id),
        FishingBanPeriod(coast="West", start_month=6, start_day=1, end_month=7, end_day=31,
                         source_id=ban_src.id),
    ])
    db.session.commit()


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        _seed()
        reset_index()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
