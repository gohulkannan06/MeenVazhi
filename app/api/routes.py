from flask import Blueprint

bp = Blueprint("api", __name__)


@bp.get("/meta")
def meta():
    # Placeholder until data_meta is loaded (Week 1, load_db.py).
    return {"app": "MeenVazhi", "data_version": None, "last_updated": None}
