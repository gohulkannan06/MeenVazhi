from flask import Flask

from .config import Config
from .extensions import db, limiter, login_manager, migrate


def create_app(config_class: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.ensure_ascii = False  # Tamil text stays readable in API responses

    db.init_app(app)
    from . import models  # noqa: F401  (register tables with SQLAlchemy)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    limiter.init_app(app)
    if not (app.debug or app.testing) and app.config["SECRET_KEY"] == "dev-only-not-secret":
        app.logger.warning("SECRET_KEY is the development default; set it in .env before deploying")

    from .admin.routes import bp as admin_bp
    from .api.routes import bp as api_bp
    from .pwa import bp as pwa_bp
    from .web.routes import bp as web_bp

    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(web_bp)
    app.register_blueprint(pwa_bp)
    app.register_blueprint(admin_bp)

    from .cli import register_cli
    register_cli(app)

    from . import i18n
    from .security import csrf_token
    from .models import DataMeta

    @app.context_processor
    def inject_i18n():
        def data_version():
            row = db.session.get(DataMeta, "data_version")
            return row.meta_value if row else None
        return {"t": i18n.translate, "month_name": i18n.month_name, "pick": i18n.pick,
                "lang": i18n.current_lang(), "data_version": data_version, "csrf_token": csrf_token}

    @app.after_request
    def security_headers(resp):
        # Inline scripts are used for small page bootstraps, hence 'unsafe-inline' for scripts.
        resp.headers.setdefault("Content-Security-Policy", "; ".join([
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob: https://*.tile.openstreetmap.org",
            "connect-src 'self' https://marine-api.open-meteo.com https://*.tile.openstreetmap.org",
            "font-src 'self'",
            "frame-ancestors 'none'",
            "base-uri 'self'",
            "form-action 'self'",
        ]))
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(self), microphone=()")
        return resp

    @app.errorhandler(404)
    @app.errorhandler(500)
    def error_page(err):
        from flask import jsonify, render_template, request

        code = getattr(err, "code", 500)
        if code == 500:
            db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify(error=getattr(err, "description", "error")), code
        return render_template("error.html", code=code), code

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
