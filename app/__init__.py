from flask import Flask

from .config import Config
from .extensions import db, migrate


def create_app(config_class: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.ensure_ascii = False  # Tamil text stays readable in API responses

    db.init_app(app)
    from . import models  # noqa: F401  (register tables with SQLAlchemy)
    migrate.init_app(app, db)

    from .api.routes import bp as api_bp
    from .web.routes import bp as web_bp

    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(web_bp)

    @app.get("/health")
    def health():
        from sqlalchemy import text

        try:
            db.session.execute(text("SELECT 1"))
            db_status = "ok"
        except Exception as exc:  # report, don't crash, so setup problems are visible
            db_status = f"error: {exc.__class__.__name__}"
        code = 200 if db_status == "ok" else 503
        return {"status": "ok" if code == 200 else "degraded", "db": db_status}, code

    return app
