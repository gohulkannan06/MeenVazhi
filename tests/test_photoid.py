import io

import numpy as np
import pytest
from PIL import Image as PILImage

from app.models import Species
from app.services import photoid


class FakeSession:
    """Stands in for the ONNX model: always 'sees' class 0 with a chosen strength."""

    def __init__(self, strength):
        self.strength = strength

    def get_inputs(self):
        class I:
            name = "image"
        return [I()]

    def run(self, _, feed):
        n = feed["image"].shape[0]
        out = np.zeros((n, 3), dtype="float32")
        out[:, 0] = self.strength
        return [out]


def _photo(size=(300, 200)):
    buf = io.BytesIO()
    PILImage.new("RGB", size, "teal").save(buf, "JPEG")
    buf.seek(0)
    return buf


def _install(monkeypatch, app, strength):
    sp = Species.query.filter_by(scientific_name="Scomberomorus commerson").one()
    other = Species.query.filter_by(scientific_name="Rhincodon typus").one()
    model = photoid._Model.__new__(photoid._Model)
    model.np = np
    model.meta = {"input_size": 64, "mean": [0.5] * 3, "std": [0.5] * 3, "temperature": 1.0, "answer_threshold": 0.8,
                  "classes": [{"aphia_id": sp.aphia_id, "scientific_name": sp.scientific_name},
                              {"aphia_id": other.aphia_id, "scientific_name": other.scientific_name},
                              {"aphia_id": 999999, "scientific_name": "Not in database"}]}
    model.session, model.input, model.mults, model.mirror = FakeSession(strength), "image", [1.0], True
    monkeypatch.setattr(photoid, "_model", lambda: model)
    return sp


def _post(client, data):
    client.get("/photo-id")
    with client.session_transaction() as s:
        token = s["_csrf"]
    return client.post("/photo-id?lang=en", data={"csrf_token": token} | data, content_type="multipart/form-data")


def test_page_without_model_says_unavailable(app, client, tmp_path):
    app.config["PHOTOID_MODEL_DIR"] = str(tmp_path)  # empty: this machine may have a published model in models/
    r = client.get("/photo-id?lang=en")
    assert r.status_code == 200 and "not switched on" in r.get_data(as_text=True)


def test_confident_answer_names_one_species(app, client, monkeypatch):
    sp = _install(monkeypatch, app, strength=12.0)
    html = _post(client, {"photo": (_photo(), "fish.jpg")}).get_data(as_text=True)
    assert "Most likely" in html and "% confident" in html and f"/species/{sp.id}" in html
    assert "Not sure" not in html


def test_unsure_answer_shows_candidates_only(app, client, monkeypatch):
    _install(monkeypatch, app, strength=0.2)
    html = _post(client, {"photo": (_photo(), "fish.jpg")}).get_data(as_text=True)
    assert "Not sure" in html and "Most likely" not in html


def test_unknown_species_ids_are_skipped_not_crashing(app, monkeypatch):
    _install(monkeypatch, app, strength=12.0)
    out = photoid.identify(_photo().read())
    assert len(out["candidates"]) == 2 and out["candidates"][0]["probability"] > 0.99


@pytest.mark.parametrize("data,key", [({}, "photoid_need_photo")])
def test_missing_photo(app, client, monkeypatch, data, key):
    _install(monkeypatch, app, strength=1.0)
    html = _post(client, data).get_data(as_text=True)
    assert "Choose a photo first" in html


def test_bad_file_and_csrf(app, client, monkeypatch):
    _install(monkeypatch, app, strength=1.0)
    html = _post(client, {"photo": (io.BytesIO(b"not an image"), "x.jpg")}).get_data(as_text=True)
    assert "not a photo we can read" in html
    assert client.post("/photo-id", data={"csrf_token": "forged"}).status_code == 400


def test_oversized_pixel_count_refused(monkeypatch):
    monkeypatch.setattr(photoid, "MAX_PIXELS", 100)
    with pytest.raises(photoid.PhotoIdError):
        photoid.load_image(_photo((50, 50)).read())
