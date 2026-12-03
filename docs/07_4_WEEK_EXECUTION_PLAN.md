# 07: 4-Week Execution Plan (day by day)

Each week has **5 build days and 1 buffer/review day (Day 6)**. If you work 5-day weeks, use the weekend as the buffer.

**Daily rhythm:**
- 15 min: plan the day from this file
- build
- 15 min: commit, push, and tick the checklist below

**Rule:** if a day slips, cut from the *stretch* list in doc 05 §B. Never cut from data quality or source tracking.

---

## Week 1: Data foundation ("no data, no app")
**Goal:** MySQL holds 10 locations, 150+ normalised species, CMFRI landings, and the first occurrence and literature records, all with sources.

### Day 1: Setup and requests
- [ ] **Send the data-request emails** (doc 02 §6) to CMFRI NMFDC, TN Fisheries and Puducherry Fisheries, cc Dr. Kumaran
- [ ] Install Python 3.12, Git, MySQL 8 and VS Code extensions (Python, SQLTools)
- [ ] Create the GitHub repo `fish-connect`, scaffold the folders (doc 03 §3), add `.gitignore` (`.env`, `data/raw/`, `.venv/`) and `.env.example`
- [ ] Create GBIF and IUCN accounts and put the credentials in `.env`
- [ ] Download the remaining PDFs: ZSI OP 216, Gurusamy 1994, ZSI OP 56, TN Fisheries at a Glance 2023-24
- [ ] Run the DDL from doc 03 §4.2 in MySQL. Create the Flask app factory with a `/health` route
- **Done when:** `flask run`, then `/health` returns `{"db":"ok"}`, and the emails are sent

### Day 2: Locations and CMFRI tables
- [ ] Write `data/manual/locations.csv`. Confirm each harbour's lat/lon on OpenStreetMap. Add Tamil names
- [ ] Hand-key or parse the CMFRI TN 2013/16/17/18 and PY 2015 tables into `resource_groups.csv` and `state_landings.csv` (script 02)
- [ ] Key the MFIS 265 annual and quarterly values (script 03)
- [ ] Fill the `sources` rows for everything so far
- **Done when:** QA confirms that the TN 2018 sum = 701,876 t, and 10 locations show on a quick Leaflet test page

### Day 3: Species seed and WoRMS
- [ ] Build `species_candidates.csv` from the CMFRI groups, the ZSI OP 216 checklist and a first GBIF species list (script 05)
- [ ] Run the WoRMS matching (script 06). Resolve unmatched names by hand
- [ ] Load the FishBase parquet with duckdb and pull facts and English/Tamil names (script 07)
- **Done when:** `species.csv` has ≥ 150 accepted species with AphiaID, family and max length

### Day 4: Occurrences
- [ ] Draw the coast buffer and submit the GBIF download (it is async and takes minutes to hours, so start it in the morning)
- [ ] Run the OBIS pull. Merge and deduplicate (script 08)
- [ ] Assign points to locations and months (script 09)
- [ ] **Literature mining, session 1:** 2 papers each for Chennai, Thoothukudi and Mandapam
- **Done when:** `occurrences_gbif_obis.csv` exists. Print a location × month coverage table

### Day 5: Literature, Tamil names, load
- [ ] **Literature mining, session 2:** Karaikal, Puducherry, Nagapattinam, Cuddalore, Colachel
- [ ] Add the ZSI checklist rows (script 11)
- [ ] Add Tamil names from Gurusamy, ZSI and FishBase (script 12)
- [ ] Run QA (script 16) and `load_db.py`
- **Done when:** MySQL is populated, `qa_report.md` has no critical failures, and the coverage numbers are recorded

### Day 6: Buffer and **mentor checkpoint 1**
- [ ] Show Dr. Kumaran: the data model, the coverage table, the source list and the QA report
- [ ] Agree on gaps (which months or locations are thin) and on Tamil-name conflicts
- [ ] Catch up on any slipped tasks

---

## Week 2: Backend and core UI
**Goal:** the full location → month → species → profile flow works in Tamil and English, with search and a map.

### Day 7: Models and core API
- [ ] SQLAlchemy models for all tables. Flask-Migrate baseline (`flask db stamp head`, since tables already exist)
- [ ] `/api/meta`, `/api/locations`, `/api/locations/<slug>/species?month=`, `/api/species/<id>`, `/api/sources`
- [ ] pytest fixtures with a test DB and 10 API tests
- **Done when:** the API returns correct JSON for Karaikal, month 8, including the documented/checklist split

### Day 8: Base layout and home page
- [ ] `base.html`: Bootstrap navbar (logo, language toggle, install button), footer with disclaimer
- [ ] i18n system: `en.json` / `ta.json`, `data-i18n` attributes, toggle saved in localStorage. Use a Tamil web font (Noto Sans Tamil, self-hosted)
- [ ] Home: location dropdown, month picker defaulting to the current month, "Show fish" button
- **Done when:** the home page works in both languages on mobile width (360 px)

### Day 9: Location page
- [ ] Species grid cards: thumb, Tamil / English / scientific names, evidence badges, protected chip
- [ ] Jan–Dec month strip (tap to switch without a page reload, via fetch)
- [ ] "No documented records" state with the explanatory text. Fishing-ban banner
- **Done when:** all 10 locations × 12 months render without errors

### Day 10: Species profile page
- [ ] Names block with 🔊 Tamil TTS, image carousel with credits, facts table (only sourced fields), conservation banner
- [ ] "Where & when recorded" list of locations with months. Sources list
- [ ] Share button (Web Share API) and Open Graph tags
- **Done when:** 5 sample species pages pass a content check against FishBase

### Day 11: Search and map
- [ ] `services/search.py`: build the rapidfuzz index at startup from `species_names` + `species`. `/api/species/search`. A navbar search box with a live dropdown
- [ ] `/map`: Leaflet map with location markers and species-count popups linking to the location page. Mini map on the home page
- **Done when:** "vanjram" (typo), "வஞ்சிரம்" and "seer" all find *Scomberomorus commerson*

### Day 12: Buffer and **mentor checkpoint 2**
- [ ] Demo the full flow on a phone (local network, `flask run --host=0.0.0.0`)
- [ ] Fix UI feedback. Write unit tests for search

---

## Week 3: Charts, PWA and extras
**Goal:** installable, offline-capable, with charts and the "beyond the paper" features.

### Day 13: Charts
- [ ] Species seasonality heatmap (`/api/species/<id>/seasonality`, chartjs-chart-matrix). Grey = no data
- [ ] Location stats: species per month bar chart, family donut
- [ ] State charts (MFIS 265 trend + quarterly, resource-group landings for the species' group) on profile and about pages
- **Done when:** the charts render with a "Source: CMFRI MFIS 265 (2025)" caption and a "not a forecast" note

### Day 14: PWA shell
- [ ] Manifest, icons (192, 512, maskable), `/sw.js` route, precache list, runtime strategies (doc 06 §3), `/offline` page
- [ ] Install button (`beforeinstallprompt`), update toast
- **Done when:** Lighthouse shows "Installable", and reloading in DevTools offline mode shows the app shell

### Day 15: Offline packs
- [ ] `/api/offline-pack/<slug>`. `offline.js` with idb stores (doc 06 §4). Download button with image progress
- [ ] Offline rendering of location and species pages from IndexedDB. "Saved on …" banner. Version check on reconnect
- **Done when:** airplane-mode test steps 1–6 (doc 06 §7) pass on a real phone

### Day 16: Legal awareness and conditions
- [ ] WPA Schedule I and IUCN data loaded (script 14). Protected banners in Tamil and English
- [ ] Fishing-ban periods table (east and west coast, ⚠️ verify the GO). Banner logic
- [ ] Open-Meteo marine card (client-side fetch, disclaimer). INCOIS PFZ deep link per sector
- **Done when:** a Schedule I species, e.g. whale shark *Rhincodon typus* (if present in the data), shows the banner. Colachel shows west-coast ban dates

### Day 17: Identify-by-features and admin
- [ ] Fill body_shape, colour and spots for the top 100 species (script 15). `/identify` wizard and `/api/identify`
- [ ] Admin: login (hashed password), species, names and occurrences CRUD, CSV import with preview and validation, data coverage view (B6)
- **Done when:** the identify flow narrows the Karaikal species list to ≤ 10 in 3 taps. A CSV import of 5 literature rows works

### Day 18: Buffer and **mentor checkpoint 3**
- [ ] Demo the installed PWA working offline. Collect feedback
- [ ] Pick 1–2 stretch features from doc 05 §B if time allows (recommended: B3 "This month near me", B4 QR posters)

---

## Week 4: Field validation, quality, deployment and report
**Goal:** live on HTTPS, field-verified Tamil names and photos, tested, documented, demo-ready.

### Day 19: Field visit, Karaikal fishing harbour (early morning)
- [ ] Bring printed species cards (top 60 species at Karaikal: photo + scientific name)
- [ ] Verify Tamil names with 3–5 fishers or traders. Photograph today's catch (date and location)
- [ ] Afternoon: update `tamil_names_field.csv`, add the photos (`licence=own`) and the `field_observation` rows. Reload the DB
- **Done when:** ≥ 40 names are field-verified and ≥ 20 own photos are added

### Day 20: Deploy
- [ ] PythonAnywhere: create the MySQL DB, upload the code (git pull), set up the virtualenv and WSGI, add env vars, load data, enable force-HTTPS (doc 08 §3)
- [ ] Test install and offline on 2 phones (Android Chrome, plus iOS Safari if available) and a desktop
- **Done when:** the public URL works, installs, and the offline test passes on the live site

### Day 21: Testing and performance
- [ ] Complete the pytest suite (API, search, validators, pipeline transforms). Target ≥ 70% coverage of `app/`
- [ ] Lighthouse on mobile: Performance ≥ 80, Accessibility ≥ 90, PWA installable. Fix image sizes, lazy-loading and contrast
- [ ] Manual test matrix (doc 08 §2)
- **Done when:** all tests pass and the Lighthouse report is saved in `docs/`

### Day 22: Polish and content
- [ ] About page (method, evidence types, disclaimer, credits). Sources page. Open-data CSV download
- [ ] Tamil translation review (ideally by a native speaker or the mentor). Fix any truncated layouts
- [ ] Repo README with screenshots, setup steps and the architecture diagram
- **Done when:** a fresh clone, following the README, runs locally in under 15 minutes

### Day 23: Report and demo prep
- [ ] Write the internship report (doc 10 §1 outline): include the coverage statistics, screenshots, the evidence model and the limitations
- [ ] Prepare the demo script and backup video (doc 10 §2). Print the QR poster (B4)

### Day 24: **Final mentor review and demo**
- [ ] Live demo, including the airplane-mode moment
- [ ] Hand over the repo, the live URL, the data CSVs and the report. List the next steps (doc 05 §C)

---

## Progress tracker
| Week | Deliverable | Status |
|---|---|---|
| 1 | Clean, sourced database (10 locations, 150+ species) | ☐ |
| 2 | Bilingual location/month/species flow + search + map | ☐ |
| 3 | Charts + installable offline PWA + legal and weather extras + admin | ☐ |
| 4 | Field-verified data, live HTTPS deployment, tests, report, demo | ☐ |
