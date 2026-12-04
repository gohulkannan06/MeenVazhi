import datetime as dt
import io

import pytest
from PIL import Image as PILImage
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Admin, DataMeta, Occurrence, Sighting, Source, Species


def _token(client, url="/sighting"):
    client.get(url)
    with client.session_transaction() as s:
        return s["_csrf"]


def _form(client, **extra):
    data = {"csrf_token": _token(client), "location": "karaikal", "observed_on": dt.date.today().isoformat(),
            "species_text": "vanjiram", "notes": "landed at dawn"}
    return data | extra


@pytest.fixture
def admin_client(app, client):
    db.session.add(Admin(username="team", password_hash=generate_password_hash("correct horse battery")))
    db.session.add(DataMeta(meta_key="data_version", meta_value="20200101.1"))
    db.session.commit()
    r = client.post("/admin/login", data={"csrf_token": _token(client, "/admin/login"), "username": "team",
                                         "password": "correct horse battery"})
    assert r.status_code == 302
    return client


def test_sighting_submission_is_pending(client):
    r = client.post("/sighting", data=_form(client))
    assert r.status_code == 200 and "alert-success" in r.get_data(as_text=True)
    s = Sighting.query.one()
    assert s.status == "pending" and s.species_text == "vanjiram"
    assert Occurrence.query.filter_by(evidence_type="field_observation").count() == 0


def test_sighting_requires_csrf_and_rejects_bots(client):
    data = _form(client)
    assert client.post("/sighting", data=data | {"csrf_token": "forged"}).status_code == 400
    assert client.post("/sighting", data=data | {"website": "spam.example"}).status_code == 400
    assert Sighting.query.count() == 0


@pytest.mark.parametrize("field,value", [("location", "atlantis"), ("observed_on", "2999-01-01"),
                                         ("observed_on", "yesterday"), ("species_text", "")])
def test_sighting_validation(client, field, value):
    r = client.post("/sighting", data=_form(client, **{field: value}))
    assert r.status_code == 200 and "alert-warning" in r.get_data(as_text=True)
    assert Sighting.query.count() == 0


def test_sighting_photo_is_reencoded_without_exif(app, client, tmp_path):
    app.config["UPLOAD_DIR"] = tmp_path
    img = PILImage.new("RGB", (2400, 1200), "navy")
    exif = PILImage.Exif()
    exif[0x8825] = {2: (10, 54, 0)}  # GPS block
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    buf.seek(0)
    data = _form(client) | {"photo": (buf, "fish.jpg")}
    client.post("/sighting", data=data, content_type="multipart/form-data")
    s = Sighting.query.one()
    saved = PILImage.open(tmp_path / s.photo_path)
    assert saved.format == "WEBP" and max(saved.size) == 1600
    assert not saved.getexif()


def test_admin_pages_need_login(client):
    for url in ("/admin/", "/admin/sightings", "/admin/import"):
        r = client.get(url)
        assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


def test_wrong_password(client, admin_client):
    admin_client.post("/admin/logout", data={"csrf_token": _token(admin_client, "/admin/")})
    r = client.post("/admin/login", data={"csrf_token": _token(client, "/admin/login"), "username": "team",
                                         "password": "nope"})
    assert r.status_code == 200 and "Wrong username or password" in r.get_data(as_text=True)


def test_approve_creates_field_observation_and_bumps_version(admin_client):
    client = admin_client
    client.post("/sighting", data=_form(client))
    s = Sighting.query.one()
    vanjiram = Species.query.filter_by(scientific_name="Scomberomorus commerson").one()
    page = client.get("/admin/sightings").get_data(as_text=True)
    assert "Scomberomorus commerson" in page  # name guess offered for the free-text species

    r = client.post(f"/admin/sightings/{s.id}/approve",
                    data={"csrf_token": _token(client, "/admin/"), "species_id": vanjiram.id})
    assert r.status_code == 302
    occ = Occurrence.query.filter_by(external_ref=f"sighting:{s.id}").one()
    assert occ.evidence_type == "field_observation" and occ.month == dt.date.today().month
    assert db.session.get(DataMeta, "data_version").meta_value != "20200101.1"
    month = client.get(f"/api/locations/karaikal/species?month={occ.month}").get_json()
    assert any(c["scientific"] == "Scomberomorus commerson" for c in month["documented"])

    client.post(f"/admin/sightings/{s.id}/reject", data={"csrf_token": _token(client, "/admin/")})
    assert Occurrence.query.filter_by(external_ref=f"sighting:{s.id}").count() == 0
    assert db.session.get(Sighting, s.id).status == "rejected"


def test_approve_without_species_is_refused(admin_client):
    admin_client.post("/sighting", data=_form(admin_client))
    s = Sighting.query.one()
    admin_client.post(f"/admin/sightings/{s.id}/approve", data={"csrf_token": _token(admin_client, "/admin/")})
    assert db.session.get(Sighting, s.id).status == "pending"


def test_import_csv(admin_client, monkeypatch, tmp_path):
    import pipeline.literature as lit
    monkeypatch.setattr(lit, "INPUT", tmp_path / "literature_records.csv")
    db.session.add(Source(code="TEAM_SEED", title="Team", source_type="expert"))
    db.session.commit()
    token = _token(admin_client, "/admin/import")

    bad = "source_code,scientific_name,location_slug,month,page_ref\nTEAM_SEED,Nofish nonexistens,karaikal,3,p1\n"
    r = admin_client.post("/admin/import", data={"csrf_token": token, "file": (io.BytesIO(bad.encode()), "x.csv")},
                          content_type="multipart/form-data")
    assert "Nothing was saved" in r.get_data(as_text=True)
    assert not (tmp_path / "literature_records.csv").exists()

    good = ("source_code,scientific_name,location_slug,month,page_ref\n"
            "TEAM_SEED,Scomberomorus commerson,karaikal,2,Table 3\n")
    r = admin_client.post("/admin/import", data={"csrf_token": token, "file": (io.BytesIO(good.encode()), "x.csv")},
                          content_type="multipart/form-data")
    assert "1 loaded into the database" in r.get_data(as_text=True)
    assert Occurrence.query.filter_by(month=2, evidence_type="literature").count() == 1
    assert "Table 3" in (tmp_path / "literature_records.csv").read_text(encoding="utf-8")


def _api_token(client):
    r = client.get("/api/csrf")
    assert r.headers["Cache-Control"] == "no-store"
    return r.get_json()["csrf_token"]


def test_api_sighting_for_offline_outbox(client):
    data = {"csrf_token": _api_token(client), "location": "karaikal", "observed_on": dt.date.today().isoformat(),
            "species_text": "vanjiram"}
    r = client.post("/api/sightings", data=data)
    assert r.status_code == 201 and r.get_json()["status"] == "pending"
    assert Sighting.query.one().species_text == "vanjiram"


def test_api_sighting_errors(client):
    token = _api_token(client)
    base = {"location": "karaikal", "observed_on": dt.date.today().isoformat(), "species_text": "x"}
    assert client.post("/api/sightings", data=base).status_code == 400                       # no token
    assert client.post("/api/sightings", data=base | {"csrf_token": token, "website": "x"}).status_code == 400
    r = client.post("/api/sightings", data=base | {"csrf_token": token, "location": "atlantis"})
    assert r.status_code == 422 and r.get_json()["error"] == "sighting_need_location"
    assert Sighting.query.count() == 0


def test_sighting_page_is_in_offline_shell(client):
    assert '"/sighting"' in client.get("/sw.js").get_data(as_text=True)
    assert 'id="sighting-form"' in client.get("/sighting").get_data(as_text=True)
