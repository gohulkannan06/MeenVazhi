import pytest

from app import create_app
from app.config import TestConfig


@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.test_client() as c:
        yield c


def test_health_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok", "db": "ok"}


def test_home_has_tamil_title(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "மீன்வழி" in res.get_data(as_text=True)
