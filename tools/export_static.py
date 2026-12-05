"""Render the app into static files that the Android app carries, so it works with no server.

Output: build/apk-site/{ta,en}/...html plus static/ files and search.json.
Run: python tools/export_static.py
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.models import Location, Occurrence, Species  # noqa: E402
from app.services import catalogue  # noqa: E402
from app.services.identify import SIZES, WATERS, shape_of  # noqa: E402

OUT = ROOT / "build" / "apk-site"
LANGS = ("ta", "en")

# texts that exist only in the Android app
APP_ONLY = {
    "ta": {"live_camera": "நேரடிக் கேமரா", "live_hint": "கேமராவை ஒரு மீனின் மீது காட்டுங்கள்", "live_unsure": "உறுதியாகத் தெரியவில்லை — அருகில், பக்கவாட்டில் காட்டுங்கள்", "capture": "படம் எடு", "close": "மூடு", "camera_denied": "கேமராவைத் திறக்க முடியவில்லை. அனுமதி அளியுங்கள்.", "save_catch": "பிடிப்பைச் சேமி", "my_catches": "என் பிடிப்புகள்", "fish_count": "மீன்களின் எண்ணிக்கை", "fish_count_unit": "மீன்", "weight_kg": "எடை (கிலோ)", "export_csv": "அனைத்தையும் CSV ஆகப் பகிர்", "no_catches": "இன்னும் பிடிப்புகள் எதுவும் சேமிக்கவில்லை.", "harbour_catches": "இங்கு என் பிடிப்புகள்", "confirm_delete": "இந்தப் பதிவை நீக்கவா?",
           "local_sighting_intro": "நீங்கள் பிடித்த அல்லது பார்த்த மீனைப் பதிவு செய்யுங்கள். பதிவு இந்தக் கைபேசியில் மட்டுமே சேமிக்கப்படும்; குழுவுக்கு அனுப்ப ‘பகிர்’ பொத்தானைப் பயன்படுத்துங்கள்.",
           "delete": "நீக்கு", "saved_local": "இந்தக் கைபேசியில் சேமிக்கப்பட்டது.",
           "save_failed_full": "சேமிக்க முடியவில்லை. சில பழைய பதிவுகளை நீக்குங்கள்.",
           "stored_title": "அனைத்தும் இந்தக் கைபேசியில் உள்ளது",
           "stored_text": "துறைமுகங்கள், மாதங்கள், இனங்கள், படங்கள், தேடல், அடையாளம் ஆகியவை இணையமின்றி இயங்கும். வரைபடப் பின்னணியும் கடல் வானிலையும் மட்டுமே இணையம் தேவைப்படும்."},
    "en": {"live_camera": "Live camera", "live_hint": "Point the camera at a fish", "live_unsure": "Not sure yet. Move closer and show it side-on.", "capture": "Capture", "close": "Close", "camera_denied": "Could not open the camera. Please allow camera access.", "save_catch": "Save catch", "my_catches": "My catches", "fish_count": "Number of fish", "fish_count_unit": "fish", "weight_kg": "Weight (kg)", "export_csv": "Share all as CSV", "no_catches": "No catches saved yet.", "harbour_catches": "My catches here", "confirm_delete": "Delete this entry?",
           "local_sighting_intro": "Record a fish you caught or saw. It is saved on this phone only; use Share to send it to the team.",
           "delete": "Delete", "saved_local": "Saved on this phone.",
           "save_failed_full": "Could not save. Delete some older sightings first.",
           "stored_title": "Everything is on this phone",
           "stored_text": "Harbours, months, species, photos, search and identification work without internet. Only the map background and sea weather need a connection."},
}
SHARED_KEYS = ["n_matches", "no_results", "identify_note", "photoid_likely", "photoid_sure", "photoid_unsure",
               "photoid_others", "photoid_working", "photoid_bad_photo", "protected_short", "share"]

SEARCH_SCRIPT = """
<script>
(async function () {
  const q = (new URLSearchParams(location.search).get("q") || "").trim();
  const input = document.querySelector('.search-field input'); if (input) input.value = q;
  if (q.length < 2) return;
  const norm = (s) => (s || "").toString().toLowerCase().replace(/[^\\p{L}\\p{M}\\p{N}]+/gu, "");
  const data = await (await fetch("/search.json")).json();
  const needle = norm(q);
  // exact substring first; then names sharing most letter pairs, so small spelling mistakes still match
  const pairs = (s) => new Set(Array.from({length: Math.max(s.length - 1, 0)}, (_, i) => s.slice(i, i + 2)));
  const np = pairs(needle);
  const scored = data.map((s) => {
    let best = 0;
    for (const name of s.k) {
      const n = norm(name); if (!n) continue;
      if (n.includes(needle)) { best = 2; break; }
      const p = pairs(n); let hit = 0; np.forEach((x) => { if (p.has(x)) hit++; });
      best = Math.max(best, 2 * hit / (np.size + p.size || 1));
    }
    return [best, s];
  }).filter((x) => x[0] >= 0.55).sort((a, b) => b[0] - a[0]).slice(0, 30);
  const box = document.getElementById("apk-results");
  const esc = (s) => (s || "").replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  box.innerHTML = scored.length ? scored.map(([, s]) => `<div class="col"><a class="species-card" href="/species/${s.id}">
    <div class="species-thumb">${s.t ? `<img src="${s.t}" alt="" loading="lazy">` : '<span class="msi">photo_camera</span>'}</div>
    <div class="body"><div class="ta">${esc(s.ta)}</div><div class="small">${esc(s.en)}</div><div class="sci">${esc(s.s)}</div></div></a></div>`).join("")
    : '<div class="col-12 text-muted">—</div>';
})();
</script>
"""


def clean(html: str) -> str:
    """Remove what only makes sense with a server: service worker script and install button."""
    html = re.sub(r'<script src="/static/js/offline\.js"></script>', "", html)
    html = re.sub(r'<button id="install-btn".*?</button>', "", html, flags=re.S)
    html = re.sub(r'<link rel="manifest"[^>]*>', "", html)
    html = html.replace("</head>", "<style>[data-pack]{display:none}</style></head>")
    return html


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def add_local_features(lang: str) -> None:
    """Give the pages that used a server their on-phone script (android/web/local.js)."""
    ui = json.loads((ROOT / "app" / "static" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
    words = {k: ui[k] for k in SHARED_KEYS} | APP_ONLY[lang]
    boot = (f"<script>window.APK_I18N = {json.dumps(words, ensure_ascii=False)};</script>"
            '<script src="/local.js"></script>')
    pages = [OUT / lang / f"{n}.html" for n in ("identify", "photo-id", "sighting")]
    pages += sorted((OUT / lang / "location").rglob("*.html"))
    for f in pages:
        html = f.read_text(encoding="utf-8")
        # drop the website's own page scripts: they submit to the server or disable buttons when offline
        html = re.sub(r"<script>(?:(?!</script>).)*?getElementById\(\"(?:photo)\"\)(?:(?!</script>).)*?</script>", "", html, flags=re.S)
        html = re.sub(r"<script>(?:(?!</script>).)*?#identify-form input(?:(?!</script>).)*?</script>", "", html, flags=re.S)
        html = re.sub(r'<div id="photoid-offline"[^>]*>.*?</div>', "", html, flags=re.S)
        write(f, html.replace("</body>", boot + "</body>"))
    dock = re.compile(r'<a class="[^"]*" href="/offline">.*?</a>', re.S)
    entry = f'<a class="" href="/sighting"><span class="msi" aria-hidden="true">add_a_photo</span>{words["my_catches"]}</a>'
    for f in (OUT / lang).rglob("*.html"):
        f.write_text(dock.sub(lambda _: entry, f.read_text(encoding="utf-8")), encoding="utf-8")
    frame = (OUT / lang / "about.html").read_text(encoding="utf-8")
    body = ('<main><div class="container pt-4" style="max-width:520px"><section class="iso-card pad text-center">'
            f'<h1 class="h4">{words["stored_title"]}</h1><p class="text-muted mb-0">{words["stored_text"]}</p>'
            "</section></div></main>")
    write(OUT / lang / "offline.html", re.sub(r"<main>.*?</main>", lambda _: body, frame, flags=re.S))


def identify_rows() -> list[dict]:
    """Data for identify-by-features on the phone, computed with the server's own rules."""
    records, where = Counter(), defaultdict(dict)
    slugs = {l.id: l.slug for l in Location.query.all()}
    for o in Occurrence.query.all():
        records[o.species_id] += o.record_count or 0
        slug = slugs.get(o.location_id)
        if slug:  # bit m set = documented in month m; bit 0 = month unknown
            where[o.species_id][slug] = where[o.species_id].get(slug, 0) | (1 << (o.month or 0))
    rows = []
    for sp in Species.query.filter(Species.taxon_group.in_(("finfish", "shark_ray"))):
        length = float(sp.max_length_cm) if sp.max_length_cm is not None else None
        size = next((k for k, (lo, hi) in SIZES.items() if length is not None and lo <= length < hi), None)
        water = next((k for k, habitats in WATERS.items() if sp.habitat in habitats), None)
        rows.append({"id": sp.id, "shape": shape_of(sp), "size": size, "water": water,
                     "n": int(records[sp.id]), "loc": where.get(sp.id, {})})
    return rows


def main() -> None:
    app = create_app()
    app.config["RATELIMIT_ENABLED"] = False
    if OUT.exists():
        shutil.rmtree(OUT)
    with app.app_context():
        slugs = [l.slug for l in Location.query.filter_by(is_active=True)]
        all_species = Species.query.all()
        ids = [s.id for s in all_species]
        index = []
        for s in all_species:
            c = catalogue.species_card(s)
            names = [n.name for n in s.names] + [s.scientific_name]
            index.append({"id": s.id, "a": s.aphia_id, "p": 1 if c["protected"] else 0, "s": s.scientific_name, "ta": c["ta"] or "", "en": c["en"] or "",
                          "t": c["thumb"] or "", "k": names})
        features = identify_rows()
    client = app.test_client()
    pages = {"index": "/", "map": "/map", "sources": "/sources", "about": "/about", "search": "/search",
             "identify": "/identify", "photo-id": "/photo-id", "sighting": "/sighting"}
    pages |= {f"species/{i}": f"/species/{i}" for i in ids}
    pages |= {f"location/{s}/{m}": f"/location/{s}?month={m}" for s in slugs for m in range(1, 13)}
    for lang in LANGS:
        for n, (name, url) in enumerate(pages.items(), 1):
            r = client.get(url + ("&" if "?" in url else "?") + f"lang={lang}")
            if r.status_code != 200:
                raise SystemExit(f"{url} -> {r.status_code}")
            html = clean(r.get_data(as_text=True))
            if name == "search":
                html = html.replace('<div class="row row-cols-2 row-cols-md-3 row-cols-xl-5 g-3">',
                                    '<div id="apk-results" class="row row-cols-2 row-cols-md-3 row-cols-xl-5 g-3">', 1)
                html = html.replace("</body>", SEARCH_SCRIPT + "</body>")
            write(OUT / lang / f"{name}.html", html)
            if n % 300 == 0:
                print(f"  {lang} {n}/{len(pages)}", flush=True)
        add_local_features(lang)
    shutil.copytree(ROOT / "app" / "static", OUT / "static")
    write(OUT / "search.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    write(OUT / "identify.json", json.dumps(features, separators=(",", ":")))
    shutil.copy2(ROOT / "android" / "web" / "local.js", OUT / "local.js")
    files = [p for p in OUT.rglob("*") if p.is_file()]
    print(f"exported {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
