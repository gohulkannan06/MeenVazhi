def test_health_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok", "db": "ok"}


def test_home_has_tamil_title(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "மீன்வழி" in res.get_data(as_text=True)


def test_security_headers(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "marine-api.open-meteo.com" in csp
    assert r.headers["X-Content-Type-Options"] == "nosniff"
