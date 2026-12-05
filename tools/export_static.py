"""Render the app into static files that the Android app carries, so it works with no server.

Output: build/apk-site/{ta,en}/...html plus static/ files and search.json.
Run: python tools/export_static.py
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.models import Location, Species  # noqa: E402
from app.services import catalogue  # noqa: E402

OUT = ROOT / "build" / "apk-site"
LANGS = ("ta", "en")

NEEDS_SERVER = {
    "ta": ("இதற்கு சேவையகம் தேவை", "படத்தால் அறிதல், வடிவ அடையாளம், மீன் பதிவு ஆகியவை மீன்வழி சேவையகத்துடன் இணைந்தால் மட்டுமே இயங்கும்.",
           "சேவையகத்துடன் இணை"),
    "en": ("This needs a server", "Photo ID, identify by features and sighting reports work only when the app is connected to a MeenVazhi server.",
           "Connect to a server"),
}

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
    return html


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
            index.append({"id": s.id, "s": s.scientific_name, "ta": c["ta"] or "", "en": c["en"] or "",
                          "t": c["thumb"] or "", "k": names})
    client = app.test_client()
    pages = {"index": "/", "map": "/map", "sources": "/sources", "about": "/about", "search": "/search"}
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
        # one page for everything that needs a live server, built on the about page's frame
        title, text, button = NEEDS_SERVER[lang]
        frame = (OUT / lang / "about.html").read_text(encoding="utf-8")
        body = (f'<main><div class="container pt-4" style="max-width:520px"><section class="iso-card pad text-center">'
                f'<h1 class="h4">{title}</h1><p class="text-muted">{text}</p>'
                f'<button class="btn btn-coral w-100" onclick="MeenVazhiApp.connect()">{button}</button></section></div></main>')
        write(OUT / lang / "needs-server.html", re.sub(r"<main>.*?</main>", lambda _: body, frame, flags=re.S))
    shutil.copytree(ROOT / "app" / "static", OUT / "static")
    write(OUT / "search.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    files = [p for p in OUT.rglob("*") if p.is_file()]
    print(f"exported {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
