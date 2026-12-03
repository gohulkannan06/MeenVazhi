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
