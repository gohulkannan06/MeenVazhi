# 08: Testing and Deployment

## 1. Automated tests (pytest)
| Area | Example tests |
|---|---|
| API | `/api/locations` returns 10 items. An unknown slug gives 404. `month=13` gives 400. The month endpoint separates documented from checklist rows. Every item has `evidence_types` and a source |
| Honesty rules | A month with no records returns empty lists **and** the disclaimer, not an error. State landings never appear in location results |
| Search | Typos, Tamil script, romanised Tamil and synonyms all resolve to the accepted species |
| Offline pack | The pack contains every species referenced in its months. The image URLs exist on disk. `data_version` matches `/api/meta` |
| Validators | Bad month, unknown species, missing source and image without a licence are all rejected (shared with the pipeline and the admin CSV import) |
| Pipeline | Haversine assignment respects the radius. WoRMS synonym mapping works. CMFRI totals reconcile |
| Admin | Routes need login. CSV import is atomic (one bad row rolls back everything) |

Run `pytest --cov=app` and keep the coverage report in `docs/`.

## 2. Manual test matrix
| Device / browser | Install | Offline pack | Tamil UI | TTS | Map | Charts |
|---|---|---|---|---|---|---|
| Android Chrome (low-end, if possible) | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |
| Android Chrome (mid-range) | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |
| iOS Safari | ☐ (Add to Home) | ☐ | ☐ | ☐ | ☐ | ☐ |
| Desktop Chrome / Edge | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |
| Desktop Firefox (no install) | n/a | ☐ | ☐ | ☐ | ☐ | ☐ |

Also test with Chrome DevTools throttling set to **Slow 3G**. The first meaningful paint should arrive within 5 s.

## 3. Deployment: PythonAnywhere (recommended)
**Why:** the free tier includes a **MySQL database** and **HTTPS** on `<username>.pythonanywhere.com`, and both are needed for a PWA. Setup is simple for Flask.

**Steps:**
1. Create an account. Open the **Databases** tab and create `<user>$fish_connect`. Note the host, user and password.
2. Open a Bash console and run `git clone` for your repo, then `mkvirtualenv fc --python=python3.12`, then `pip install -r requirements.txt`.
3. Load the data. Run `mysql … < schema.sql`, then `python -m pipeline.load_db`. Run it on PythonAnywhere itself, or upload the processed CSVs and run the loader.
4. On the **Web** tab: add a manual config (Flask). Set the WSGI file to import `create_app()`, set the virtualenv path, and map static files `/static/` to `app/static/`.
5. Set the env vars (`DATABASE_URL`, `SECRET_KEY`) in the WSGI file or a `.env` loaded by python-dotenv.
6. Turn on **Force HTTPS** and reload.

**Free-tier caveats (⚠️ check the current terms):**
- Outbound internet from the *server* is limited to an allowlist. That is why the weather card calls Open-Meteo **from the browser**, and why the data pipeline runs **on your PC**.
- The free web app must be renewed every few months from the dashboard.
- CPU and storage are limited. Keep images small (webp, so the whole set stays at about 30–50 MB).

**Alternative:** Render or Railway for Flask (free web service, sleeps when idle) with an external MySQL such as Aiven's free tier. It needs more setup, but auto-deploys from GitHub.

## 4. Production checklist
- [ ] `DEBUG=False`. `SECRET_KEY` is random. The admin password is strong and hashed
- [ ] Flask-Limiter on `POST /api/sightings` and on admin login
- [ ] Uploaded photos: size limit (5 MB), type check (jpeg/png/webp), re-encoded with Pillow (this also strips EXIF GPS)
- [ ] CSP header allowing only self, OSM tiles and Open-Meteo
- [ ] The service worker version is bumped on every deploy
- [ ] A `data_meta.last_updated` stamp is shown in the footer
- [ ] A backup is taken: `mysqldump` of the DB, kept with the processed CSVs in the repo or a release asset
