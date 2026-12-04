"""Download the UI fonts once and keep them in the app, so it needs no font CDN (offline use, strict CSP).

Fonts: Inter and Noto Sans Tamil (SIL Open Font License), Material Symbols Outlined subset to the
icons listed below (Apache 2.0). Run: python tools/fetch_ui_assets.py
"""
import re
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent.parent / "app" / "static" / "vendor" / "fonts"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"}
ICONS = sorted("""add add_a_photo air anchor arrow_back arrow_forward biotech calendar_month category check_circle
checklist chevron_right close cloud_done cloud_download cloud_off database download error expand_more explore_off
filter_alt gavel help home info install_desktop install_mobile language location_on logout map menu_book open_in_new
photo_camera photo_library priority_high public refresh remove sailing schedule search search_off send sensors share
straighten sync tune upload_file verified verified_user view_in_ar visibility volume_up warning water waves
wifi_off""".split())


def css(query: str) -> str:
    r = requests.get("https://fonts.googleapis.com/css2?" + query, headers=UA, timeout=60)
    r.raise_for_status()
    return r.text


def save(url: str, name: str) -> None:
    r = requests.get(url, headers=UA, timeout=120)
    r.raise_for_status()
    (OUT / name).write_bytes(r.content)
    print(f"{name}: {len(r.content) / 1024:.0f} KB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for family, subsets in (("Inter", ["latin"]), ("Noto+Sans+Tamil", ["tamil"])):
        text = css(f"family={family}:wght@400..700&display=swap")
        for subset in subsets:
            m = re.search(r"/\* %s \*/.*?url\((https://[^)]+\.woff2)\)" % subset, text, re.S)
            save(m.group(1), f"{family.replace('+', '-').lower()}-{subset}-var.woff2")
    text = css("family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@24,400,0..1,0&icon_names="
               + ",".join(ICONS) + "&display=block")
    save(re.search(r"url\((https://[^)]+)\)", text).group(1), "material-symbols-subset.woff2")


if __name__ == "__main__":
    main()
