"""flask --app wsgi create-admin <username>"""
import click
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import Admin


def register_cli(app):
    @app.cli.command("create-admin")
    @click.argument("username")
    @click.password_option()
    def create_admin(username: str, password: str):
        """Create an admin account, or reset its password."""
        if len(password) < 10:
            raise click.BadParameter("use at least 10 characters", param_hint="password")
        db.create_all()
        admin = Admin.query.filter_by(username=username).first() or Admin(username=username)
        admin.password_hash = generate_password_hash(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"admin '{username}' saved")
