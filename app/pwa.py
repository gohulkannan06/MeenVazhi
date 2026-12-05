"""PWA endpoints: service worker, web app manifest, offline fallback page."""
from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, render_template, render_template_string, url_for

from .extensions import db
from .models import DataMeta

bp = Blueprint("pwa", __name__)
SW_SOURCE = Path(__file__).parent / "sw.js"
APP_VERSION = "3"  # bump when shell files change in a way the data version does not capture

SHELL_STATIC = [
    "vendor/bootstrap/bootstrap.min.css", "vendor/bootstrap/bootstrap.bundle.min.js",
    "vendor/leaflet/leaflet.css", "vendor/leaflet/leaflet.js", "vendor/chartjs/chart.umd.min.js",
    "vendor/fonts/inter-latin-var.woff2", "vendor/fonts/noto-sans-tamil-tamil-var.woff2",
    "vendor/fonts/material-symbols-subset.woff2", "img/brand/mark.svg",
    "css/app.css", "js/offline.js", "js/map.js", "js/weather.js",
    "icons/icon-192.png", "icons/icon-512.png", "icons/favicon-32.png",
    "i18n/en.json", "i18n/ta.json",
]


def _data_version() -> str:
    row = db.session.get(DataMeta, "data_version")
    return row.meta_value if row else "0"


@bp.get("/sw.js")
def service_worker():
    shell = ["/offline", "/sighting"] + [url_for("static", filename=f) for f in SHELL_STATIC]
    body = render_template_string(SW_SOURCE.read_text(encoding="utf-8"),
                                  version=f"{APP_VERSION}-{_data_version()}", shell_files=shell)
    resp = current_app.response_class(body, mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@bp.get("/manifest.webmanifest")
def manifest():
    data = {
        "name": "MeenVazhi – மீன்வழி",
        "short_name": "மீன்வழி",
        "description": "Which fish, where, and when along the Tamil Nadu & Puducherry coast",
        "start_url": "/?source=pwa",
        "scope": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#0b5d7a",
        "lang": "ta-IN",
        "icons": [
            {"src": url_for("static", filename="icons/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": url_for("static", filename="icons/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": url_for("static", filename="icons/maskable-512.png"), "sizes": "512x512",
             "type": "image/png", "purpose": "maskable"},
        ],
    }
    resp = current_app.response_class(current_app.json.dumps(data), mimetype="application/manifest+json")
    return resp


@bp.get("/offline")
def offline():
    return render_template("offline.html")
