"""Tiny i18n helper: UI strings live in static/i18n/{en,ta}.json (shared with client-side JS)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from flask import request

LANGS = ("ta", "en")
DEFAULT_LANG = "ta"
_DIR = Path(__file__).parent / "static" / "i18n"


@lru_cache(maxsize=None)
def strings(lang: str) -> dict:
    return json.loads((_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def current_lang() -> str:
    lang = request.args.get("lang") or request.cookies.get("lang") or DEFAULT_LANG
    return lang if lang in LANGS else DEFAULT_LANG


def translate(key: str, **kwargs) -> str:
    value = strings(current_lang()).get(key) or strings("en").get(key) or key
    if isinstance(value, str) and kwargs:
        for k, v in kwargs.items():
            value = value.replace("{" + k + "}", str(v))
    return value


def month_name(month: int, short: bool = False) -> str:
    return strings(current_lang())["months_short" if short else "months"][month - 1]


def pick(ta_value, en_value):
    """Choose the Tamil or English variant of a content field, falling back to the other."""
    if current_lang() == "ta":
        return ta_value or en_value
    return en_value or ta_value
