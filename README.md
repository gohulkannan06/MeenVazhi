# 🐟 MeenVazhi · மீன்வழி

**Which fish, where, and when along the Tamil Nadu & Puducherry coast.**
**உங்கள் கடற்கரையில், இந்த மாதம், எந்த மீன்?**

MeenVazhi ("fish guide") is a bilingual web app (PWA). It shows the marine fish species recorded at coastal locations in Tamil Nadu and Puducherry, month by month. Each species has its Tamil, English and scientific names, photos, identifying features and the source of every record. Saved locations stay readable without an internet connection.

மீன்வழி என்பது தமிழ்நாடு மற்றும் புதுச்சேரி கடற்கரைப் பகுதிகளில் பதிவு செய்யப்பட்ட கடல் மீன் இனங்களை இடம் மற்றும் மாதம் வாரியாகக் காட்டும் இணையச் செயலி. ஒவ்வொரு மீனுக்கும் தமிழ், ஆங்கிலம், அறிவியல் பெயர்கள், படங்கள், அடையாளக் குறிப்புகள் மற்றும் தரவு ஆதாரங்கள் வழங்கப்படுகின்றன. இணைய இணைப்பு இல்லாதபோதும் சேமித்த தகவல்களைப் பார்க்கலாம்.

> ⚠️ Records show documented past presence, not guaranteed availability on any day.
> குறிப்பு: இவை கடந்த காலப் பதிவுகள் மட்டுமே; குறிப்பிட்ட நாளில் அந்த மீன் கிடைக்கும் என்பதற்கான உத்தரவாதம் அல்ல.

*Internship project · NIT Puducherry, Karaikal · Mentor: Dr. Kumaran*

---

## Tech stack
- **Backend:** Python 3.12, Flask, SQLAlchemy and MySQL 8
- **Frontend:** Bootstrap 5, vanilla JS, Leaflet and Chart.js
- **Offline support (PWA):** service worker, Cache Storage and IndexedDB
- **Data pipeline:** pandas, WoRMS, FishBase, GBIF/OBIS and CMFRI publications

## Quick start (local)
```powershell
# 1. Prerequisites: Python 3.12, MySQL 8, Git
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt   # app + data pipeline + tests (the server needs only requirements.txt)

# 2. Database
copy .env.example .env      # then edit DATABASE_URL and SECRET_KEY
python -m pipeline.load_db  # creates the tables and loads the processed data

# 3. Run
flask --app wsgi run
# open http://127.0.0.1:5000/health  ->  {"status": "ok", "db": "ok"}
```
If MySQL isn't set up yet, leave `DATABASE_URL` empty. The app then falls back to a local SQLite file for development.

Useful commands:
- `python -m pytest`: runs the test suite.
- `python -m pipeline.qa`: writes the data-quality report to `docs/QA_REPORT.md`.
- `python -m pipeline.report_data`: writes the figures, tables and reference list for the internship report to `docs/REPORT_DATA.md`. `docs/DEMO_SCRIPT.md` is the demo run sheet.
- Photo identification: `pip install -r requirements-ml.txt` (torch from the CUDA index), then `python -m ml.dataset`, `python -m ml.train`, `python -m ml.improve`, `python -m ml.publish`. Results and limits are in `docs/MODEL_CARD.md`; the model file goes in `models/` (not in git).
- UI: plain CSS design system in `app/static/css/app.css`; fonts and icons are self-hosted (`python tools/fetch_ui_assets.py`), logo and app icons come from `python tools/make_brand.py`.
- Android app: `python tools/export_static.py` then `python android/build_apk.py` (needs JDK 17, an Android SDK, `android-sdk/libs/ort.aar` and a published model). Everything runs on the phone: catalogue, search, identify, photo and live-camera ID, and a catch log with CSV export.
- `flask --app wsgi create-admin <name>`: creates an admin account for moderating sightings and importing records at `/admin`.

The deployment guide is [`docs/DEPLOY.md`](docs/DEPLOY.md). The data-entry guide for papers and field visits is [`docs/DATA_ENTRY.md`](docs/DATA_ENTRY.md).

## Project layout
```
app/            Flask application (api, web blueprints, models, static, templates)
db/schema.sql   MySQL 8 schema (utf8mb4, Tamil-safe)
data/manual/    Hand-curated CSVs (locations, literature records, Tamil names)
data/processed/ Clean CSVs produced by the pipeline
pipeline/       Data collection and cleaning scripts
docs/           Execution plan, dataset sources, architecture
tests/          pytest suite
```

## Documentation
The full plan is in [`docs/`](docs/00_README.md). It covers the dataset sources, database design, the 4-week schedule, PWA design, risks and the report outline.

## Data sources and credits
The data comes from:
- **ICAR-CMFRI:** landing estimates and publications
- **WoRMS** and **FishBase**
- **GBIF** and **OBIS**
- **Zoological Survey of India**
- field observations at Karaikal fishing harbour

Each record in the app links to its source. Images are shown with their author and licence.
