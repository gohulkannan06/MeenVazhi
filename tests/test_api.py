def test_locations_list(client):
    data = client.get("/api/locations").get_json()
    assert [l["slug"] for l in data] == ["karaikal", "colachel"]  # north to south
    assert data[0]["name_ta"] == "காரைக்கால்"


def test_month_view_splits_documented_and_checklist(client):
    data = client.get("/api/locations/karaikal/species?month=8").get_json()
    assert [s["scientific"] for s in data["documented"]] == ["Scomberomorus commerson"]
    doc = data["documented"][0]
    assert doc["evidence_types"] == ["literature", "occurrence_record"]
    assert doc["n_records"] == 4
    assert doc["best_confidence"] == "high"
    assert doc["latest_year"] == 2021
    assert doc["sources"] == ["TEST_SRC"]
    # month-less checklist rows never appear as "documented in this month"
    assert [s["scientific"] for s in data["checklist_only"]] == ["Rhincodon typus"]
    assert data["checklist_only"][0]["protected"] is True


def test_empty_month_is_not_an_error_and_keeps_disclaimer(client):
    res = client.get("/api/locations/karaikal/species?month=2")
    data = res.get_json()
    assert res.status_code == 200
    assert data["documented"] == []
    assert "not guaranteed" in data["disclaimer"]["en"]


def test_ban_banner_depends_on_coast(client):
    assert client.get("/api/locations/karaikal/species?month=5").get_json()["ban"]["coast"] == "East"
    assert client.get("/api/locations/karaikal/species?month=7").get_json()["ban"] is None
    assert client.get("/api/locations/colachel/species?month=7").get_json()["ban"]["coast"] == "West"


def test_bad_month_and_unknown_location(client):
    assert client.get("/api/locations/karaikal/species?month=13").status_code == 400
    assert client.get("/api/locations/karaikal/species").status_code == 400
    res = client.get("/api/locations/atlantis/species?month=1")
    assert res.status_code == 404 and "atlantis" in res.get_json()["error"]


def test_search_typo_tamil_and_english(client):
    for q in ["vanjram", "வஞ்சிரம்", "spanish mackerel", "Scomberomorus commerson"]:
        hits = client.get(f"/api/species/search?q={q}").get_json()
        assert hits and hits[0]["scientific"] == "Scomberomorus commerson", q


def test_species_detail_and_seasonality(client):
    sid = client.get("/api/species/search?q=vanjiram").get_json()[0]["id"]
    d = client.get(f"/api/species/{sid}").get_json()
    assert d["ta"] == "வஞ்சிரம்"
    assert d["resource_group"] == "S. commersoni"
    assert d["group_landings"][0]["tonnes"] == 5612
    assert d["recorded_at"][0]["months"] == [8]
    s = client.get(f"/api/species/{sid}/seasonality").get_json()
    karaikal = next(r for r in s["rows"] if r["location"] == "karaikal")
    assert karaikal["counts"][7] == 4 and sum(karaikal["counts"]) == 4
    assert client.get("/api/species/99999").status_code == 404


def test_meta_counts(client):
    m = client.get("/api/meta").get_json()
    assert m["counts"] == {"locations": 2, "species": 2, "occurrences": 3}
