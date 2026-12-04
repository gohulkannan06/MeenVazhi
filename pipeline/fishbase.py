"""Step 07: species facts and common names from FishBase (release v25.04, parquet).

Downloads (once) to data/raw/fishbase/: species.parquet, comnames.parquet
Outputs:
  data/processed/species_facts.csv          SpecCode, max length, depth range, habitat, importance
  data/processed/species_names_fishbase.csv  English (FishBase name) + Tamil names recorded for INDIA

Tamil names: only C_Code 356 (India). Sri Lankan Tamil names (C_Code 144) are left out because
usage differs. Tamil-script names -> lang "ta"; Roman-script names -> lang "ta_latn".

Run: python -m pipeline.fishbase
"""
from __future__ import annotations

import duckdb
import requests

from pipeline.common import HTTP_HEADERS, PROCESSED, RAW, read_csv, write_csv

RELEASE = "v25.04"
BASE = f"https://data.source.coop/cboettig/fishbase/fb/{RELEASE}/parquet"
TABLES = ("species", "comnames")
MAX_NAMES_PER_LANG = 6


def ensure_downloaded() -> None:
    folder = RAW / "fishbase"
    folder.mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        path = folder / f"{t}.parquet"
        if not path.exists():
            print(f"downloading FishBase {t}.parquet ...")
            res = requests.get(f"{BASE}/{t}.parquet", headers=HTTP_HEADERS, timeout=300)
            res.raise_for_status()
            path.write_bytes(res.content)


# FishBase BodyShapeI -> the app's identify-by-features vocabulary
SHAPES = {"elongated": "elongated", "fusiform / normal": "fusiform", "short and / or deep": "deep",
          "eel-like": "eel", "other": "other", "other (see remarks)": "other"}


def clean(name: str | None) -> str:
    return " ".join((name or "").replace("\xa0", " ").split())


def main() -> None:
    ensure_downloaded()
    species = read_csv(PROCESSED / "species.csv")
    con = duckdb.connect()
    sp_path = (RAW / "fishbase" / "species.parquet").as_posix()
    cn_path = (RAW / "fishbase" / "comnames.parquet").as_posix()
    con.execute(f"create view fb as select * from '{sp_path}'")
    con.execute(f"create view cn as select * from '{cn_path}'")

    con.execute("create table ours(scientific_name varchar)")
    con.executemany("insert into ours values (?)", [(s["scientific_name"],) for s in species])

    facts = con.execute("""
        select o.scientific_name, fb.SpecCode, fb.FBname, fb.Length, fb.DepthRangeShallow, fb.DepthRangeDeep,
               fb.DemersPelag, fb.Importance, fb.BodyShapeI, fb.Fresh, fb.Brack, fb.Saltwater
        from ours o join fb on lower(fb.Genus || ' ' || fb.Species) = lower(o.scientific_name)
    """).fetchall()
    fact_rows = []
    for sci, code, fbname, length, dmin, dmax, habitat, importance, shape, fresh, brack, salt in facts:
        waters = [w for w, flag in (("fresh", fresh), ("brackish", brack), ("marine", salt)) if flag]
        fact_rows.append({
            "scientific_name": sci, "fishbase_spec_code": code, "fb_name": clean(fbname),
            "max_length_cm": length if length else "",
            "depth_min_m": int(dmin) if dmin is not None else "",
            "depth_max_m": int(dmax) if dmax is not None else "",
            "habitat": habitat if habitat and habitat != "unknown" else "",
            "fishery_importance": clean(importance),
            "body_shape": SHAPES.get((shape or "").lower(), ""),
            "waters": ",".join(waters),  # FishBase Fresh/Brack/Saltwater flags
        })
    write_csv(PROCESSED / "species_facts.csv", fact_rows)

    codes = {r["scientific_name"]: r["fishbase_spec_code"] for r in fact_rows}
    names_rows = []
    for r in fact_rows:
        if r["fb_name"]:
            names_rows.append({"scientific_name": r["scientific_name"], "lang": "en", "name": r["fb_name"],
                               "is_preferred": 1, "region_note": ""})
    tamil = con.execute("""
        select SpecCode, ComName, Script from cn
        where Language = 'Tamil' and C_Code = '356' and coalesce(Misspelling, 0) = 0
        order by SpecCode, coalesce(PreferredName, 0) desc, autoctr
    """).fetchall()
    by_code: dict[int, list[tuple[str, str]]] = {}
    for code, name, script in tamil:
        by_code.setdefault(code, []).append((clean(name), script))
    for sci, code in codes.items():
        seen = {"ta": [], "ta_latn": []}
        for name, script in by_code.get(code, []):
            lang = "ta" if script == "Tamil" else "ta_latn"
            if name and name.lower() not in [n.lower() for n in seen[lang]] and len(seen[lang]) < MAX_NAMES_PER_LANG:
                seen[lang].append(name)
        for lang, names in seen.items():
            for i, n in enumerate(names):
                names_rows.append({"scientific_name": sci, "lang": lang, "name": n, "is_preferred": int(i == 0),
                                   "region_note": "India (FishBase)"})
    write_csv(PROCESSED / "species_names_fishbase.csv", names_rows)

    n_ta = len({r["scientific_name"] for r in names_rows if r["lang"] == "ta"})
    print(f"species: {len(species)}  matched in FishBase: {len(fact_rows)}  "
          f"with English name: {sum(1 for r in fact_rows if r['fb_name'])}  with Tamil-script name: {n_ta}")


if __name__ == "__main__":
    main()
