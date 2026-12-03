def _names(resp):
    return [r["scientific"] for r in resp.get_json()["results"]]


def test_identify_by_shape(client):
    assert _names(client.get("/api/identify?shape=fusiform")) == ["Scomberomorus commerson"]
    assert _names(client.get("/api/identify?shape=shark")) == ["Rhincodon typus"]
    assert _names(client.get("/api/identify?shape=ray")) == []


def test_identify_combined_filters(client):
    assert _names(client.get("/api/identify?size=large&water=reef")) == ["Scomberomorus commerson"]
    assert _names(client.get("/api/identify?size=small")) == []
    r = client.get("/api/identify?water=surface").get_json()
    assert r["total"] == 1 and r["results"][0]["shape"] == "shark"


def test_identify_by_location_and_month(client):
    # Karaikal has Vanjiram in August and a month-less whale shark checklist record.
    assert set(_names(client.get("/api/identify?location=karaikal"))) == {"Scomberomorus commerson",
                                                                         "Rhincodon typus"}
    assert _names(client.get("/api/identify?location=karaikal&month=8")) == ["Scomberomorus commerson"]
    assert _names(client.get("/api/identify?location=karaikal&month=1")) == []
    assert _names(client.get("/api/identify?location=colachel")) == []


def test_identify_rejects_bad_filters(client):
    for q in ("shape=blob", "size=huge", "water=sky", "month=13", "location=atlantis"):
        r = client.get(f"/api/identify?{q}")
        assert r.status_code == 400, q
        assert "error" in r.get_json()


def test_identify_page(client):
    html = client.get("/identify").get_data(as_text=True)
    assert 'id="identify-form"' in html and 'id="identify-results"' in html
    html = client.get("/identify?shape=fusiform").get_data(as_text=True)
    assert "/species/" in html
    assert client.get("/identify?shape=bad").status_code == 200
