import pytest


@pytest.mark.parametrize("url", ["/", "/?lang=en", "/location/karaikal?month=8", "/location/karaikal?month=2",
                                 "/location/colachel?month=7", "/search?q=vanjiram", "/search", "/map",
                                 "/sources", "/about"])
def test_pages_render(client, url):
    assert client.get(url).status_code == 200


def test_location_page_tamil_by_default(client):
    html = client.get("/location/karaikal?month=8").get_data(as_text=True)
    assert 'lang="ta"' in html
    assert "ஆகஸ்ட் மாதத்தில் பதிவானவை" in html      # "Documented in August"
    assert "வஞ்சிரம்" in html and "Scomberomorus commerson" in html
    assert "இப்பகுதியில் அறியப்பட்டவை" in html       # checklist section (whale shark)


def test_language_toggle_sets_cookie(client):
    res = client.get("/lang/en?next=/location/karaikal?month=8")
    assert res.status_code == 302 and "lang=en" in res.headers["Set-Cookie"]
    html = client.get("/location/karaikal?month=8").get_data(as_text=True)
    assert "Documented in August" in html


def test_open_redirect_blocked(client):
    res = client.get("/lang/en?next=https://evil.example")
    assert res.headers["Location"] == "/"


def test_empty_month_message_and_ban_banner(client):
    html = client.get("/location/karaikal?month=5&lang=en").get_data(as_text=True)
    assert "No documented records for this month yet" in html
    assert "Fishing ban season" in html


def test_species_page_protected_banner(client):
    sid = client.get("/api/species/search?q=whale shark").get_json()[0]["id"]
    html = client.get(f"/species/{sid}?lang=en").get_data(as_text=True)
    assert "Protected species" in html


def test_unknown_pages_404(client):
    assert client.get("/location/atlantis").status_code == 404
    assert client.get("/species/99999").status_code == 404
    assert client.get("/lang/fr").status_code == 404


def test_inland_species_badge(app, client):
    from app.extensions import db
    from app.models import Species
    sp = Species.query.filter_by(scientific_name="Scomberomorus commerson").one()
    assert not sp.is_inland
    sp.waters = "fresh,brackish"  # pretend, to exercise the badge
    db.session.commit()
    assert sp.is_inland
    html = client.get(f"/species/{sp.id}?lang=en").get_data(as_text=True)
    assert "fresh water, brackish water" in html and "Not a sea fish" in html
    month = client.get("/location/karaikal?month=8&lang=en").get_data(as_text=True)
    assert "badge-inland" in month


def test_thin_location_points_to_better_documented_places(app, client, monkeypatch):
    from app.extensions import db
    from app.models import Location
    from app.services import catalogue
    empty = Location(slug="empty-place", name_en="Empty Place", name_ta="வெற்றிடம்", district="Nagapattinam",
                     state="Tamil Nadu", coast="East", location_type="landing_centre", latitude=10.4, longitude=79.8)
    db.session.add(empty)
    db.session.commit()
    monkeypatch.setattr(catalogue, "THIN_LOCATION", 1)  # the fixtures hold only a few species
    kar = Location.query.filter_by(slug="karaikal").one()
    assert catalogue.nearby_with_records(kar) == []  # has records: nothing to suggest
    near = catalogue.nearby_with_records(empty)
    assert near and near[0]["location"].slug == "karaikal" and 40 < near[0]["km"] < 80
    html = client.get("/location/empty-place?month=8&lang=en").get_data(as_text=True)
    assert "Little has been documented here yet" in html and "/location/karaikal" in html


def test_error_pages_and_search_suggestions(client):
    r = client.get("/no-such-page?lang=en")
    assert r.status_code == 404 and "Page not found" in r.get_data(as_text=True)
    assert client.get("/api/no-such-thing").get_json()["error"]
    html = client.get("/search?q=zzzzqqqq&lang=en").get_data(as_text=True)
    assert "search-field" in html
    assert client.get("/map?lang=en").get_data(as_text=True).count('id="map-panel"') == 1


def test_admin_dashboard_renders(app, client):
    from werkzeug.security import generate_password_hash
    from app.extensions import db
    from app.models import Admin, DataMeta
    db.session.add(Admin(username="team", password_hash=generate_password_hash("correct horse battery")))
    db.session.merge(DataMeta(meta_key="data_version", meta_value="20200101.1"))
    db.session.commit()
    client.get("/admin/login")
    with client.session_transaction() as s:
        token = s["_csrf"]
    client.post("/admin/login", data={"csrf_token": token, "username": "team", "password": "correct horse battery"})
    html = client.get("/admin/").get_data(as_text=True)
    assert "Sightings waiting" in html and "ev-occurrence_record" in html
