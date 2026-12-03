"""Fuzzy species search across Tamil, romanised Tamil, English and scientific names."""
from __future__ import annotations

from rapidfuzz import fuzz, process

from ..models import Species

_index: list[tuple[str, int, str]] | None = None  # (normalised name, species_id, lang)


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def build_index() -> list[tuple[str, int, str]]:
    entries = []
    for sp in Species.query.all():
        entries.append((_norm(sp.scientific_name), sp.id, "scientific"))
        for n in sp.names:
            entries.append((_norm(n.name), sp.id, n.lang))
    return entries


def reset_index() -> None:
    global _index
    _index = None


def search(query: str, limit: int = 10, min_score: int = 60) -> list[dict]:
    global _index
    q = _norm(query)
    if not q:
        return []
    if _index is None:
        _index = build_index()
    choices = [e[0] for e in _index]
    hits = process.extract(q, choices, scorer=fuzz.WRatio, limit=limit * 4)
    best: dict[int, dict] = {}
    for _, score, idx in hits:
        if score < min_score:
            continue
        name, sid, lang = _index[idx]
        if sid not in best or score > best[sid]["score"]:
            best[sid] = {"species_id": sid, "matched": name, "matched_lang": lang, "score": round(score, 1)}
    return sorted(best.values(), key=lambda h: -h["score"])[:limit]
