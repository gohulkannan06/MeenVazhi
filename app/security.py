"""Small CSRF guard for the HTML forms (session token, checked on every POST that uses it)."""
from __future__ import annotations

import hmac
import secrets
from functools import wraps

from flask import abort, request, session


def csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def csrf_protect(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            if not sent or not hmac.compare_digest(sent, session.get("_csrf", "")):
                abort(400, description="Form expired. Reload the page and try again.")
        return view(*args, **kwargs)
    return wrapped
