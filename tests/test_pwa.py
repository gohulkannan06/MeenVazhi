def test_service_worker_served_as_js(client):
    r = client.get("/sw.js")
    assert r.status_code == 200
    assert r.mimetype == "application/javascript"
    assert r.headers["Cache-Control"] == "no-cache"
    body = r.get_data(as_text=True)
    assert "{{" not in body and "/offline" in body and "/static/css/app.css" in body


def test_manifest(client):
    r = client.get("/manifest.webmanifest")
    assert r.status_code == 200
    m = r.get_json(force=True)
    assert m["display"] == "standalone" and m["start_url"].startswith("/")
    assert {i["sizes"] for i in m["icons"]} >= {"192x192", "512x512"}
    assert any(i.get("purpose") == "maskable" for i in m["icons"])


def test_offline_page(client):
    r = client.get("/offline")
    assert r.status_code == 200
    assert 'id="saved-list"' in r.get_data(as_text=True)


def test_offline_pack(client):
    r = client.get("/api/offline-pack/karaikal")
    assert r.status_code == 200
    p = r.get_json()
    assert p["location"]["slug"] == "karaikal"
    assert "/location/karaikal?month=1" in p["page_urls"]
    assert "/location/karaikal?month=12" in p["page_urls"]
    assert "/offline" in p["page_urls"]
    assert p["species_ids"]
    assert all(f"/species/{sid}" in p["page_urls"] for sid in p["species_ids"])


def test_offline_pack_unknown_location(client):
    r = client.get("/api/offline-pack/atlantis")
    assert r.status_code == 404
    assert "error" in r.get_json()


def test_pages_include_pwa_hooks(client):
    html = client.get("/location/karaikal?month=5").get_data(as_text=True)
    assert 'rel="manifest"' in html and "js/offline.js" in html
    assert 'data-pack="karaikal"' in html and 'id="saved-stamp"' in html
    assert "window.MV_I18N" in html
