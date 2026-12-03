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
    from .pwa import bp as pwa_bp
    from .web.routes import bp as web_bp

    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(web_bp)
    app.register_blueprint(pwa_bp)

    from . import i18n
    from .models import DataMeta

    @app.context_processor
    def inject_i18n():
        def data_version():
            row = db.session.get(DataMeta, "data_version")
            return row.meta_value if row else None
        return {"t": i18n.translate, "month_name": i18n.month_name, "pick": i18n.pick,
                "lang": i18n.current_lang(), "data_version": data_version}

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
