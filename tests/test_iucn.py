from pipeline.iucn import latest_global


def _a(code, year, latest, scope="Global"):
    return {"red_list_category_code": code, "year_published": year, "latest": latest, "assessment_id": year,
            "scopes": [{"description": {"en": scope}}]}


def test_picks_latest_global_assessment():
    got = latest_global({"assessments": [_a("LC", 2011, False), _a("NT", 2023, True), _a("EN", 2024, True, "Europe")]})
    assert got == {"iucn_category": "NT", "iucn_year": "2023", "assessment_id": "2023"}


def test_ignores_unknown_codes_and_empty():
    assert latest_global({"assessments": []}) is None
    assert latest_global({"assessments": [_a("LR/lc", 1996, True)]}) is None


def test_species_page_shows_readable_category(app, client):
    from app.extensions import db
    from app.models import Species
    whale = Species.query.filter_by(scientific_name="Rhincodon typus").one()
    whale.conservation.iucn_category, whale.conservation.iucn_year = "EN", 2016
    db.session.commit()
    en = client.get(f"/species/{whale.id}?lang=en").get_data(as_text=True)
    assert "Endangered" in en and "assessed 2016" in en and "iucn-EN" in en
    ta = client.get(f"/species/{whale.id}?lang=ta").get_data(as_text=True)
    assert "அருகிவரும் இனம்" in ta
