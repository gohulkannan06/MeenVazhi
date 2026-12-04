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
