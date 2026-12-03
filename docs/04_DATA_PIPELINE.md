# 04: Data Pipeline (Week 1)

All scripts live in `fish-connect/pipeline/`. Each reads from `data/raw` or `data/manual` and writes to `data/interim` or `data/processed`.

Every script must be:
- **re-runnable**: running it twice gives the same result
- **logged**: it prints row counts in and out

Run them in order with `python -m pipeline.run_all`.

> Safety: run scripts that parse downloaded files with `python -I`. Keep downloads in `data/raw/<source>/` and never put scripts inside those folders.

## 0. Setup (this PC currently has no Python)
```powershell
winget install Python.Python.3.12
winget install Git.Git
winget install Oracle.MySQL        # or MySQL Installer / Docker Desktop + docker-compose
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install flask flask-sqlalchemy flask-migrate flask-login flask-limiter pymysql python-dotenv `
            pandas requests pdfplumber duckdb pygbif pyobis rapidfuzz pillow pytest pytest-flask
```

## 1. Script sequence
| # | Script | Input | Output | Notes |
|---|---|---|---|---|
| 01 | `01_locations.py` | `data/manual/locations.csv` (10 rows from doc 01 §3.1) | `processed/locations.csv` | Validate lat/lon. Add Tamil names. Optionally confirm coordinates with Nominatim |
| 02 | `02_cmfri_tables.py` | CMFRI TN 2013/16/17/18 and PY 2015 tables (PDF to text with `pdfplumber`, or hand-keyed CSV) | `processed/resource_groups.csv`, `processed/state_landings.csv` | 83 groups with parent and assemblage. Totals must equal the PDF "Total" row (e.g. TN 2018 = **701,876 t**) |
| 03 | `03_mfis265.py` | `data/manual/mfis265_annual.csv` (hand-keyed from Fig. 1 and Fig. 7), quarterly values read from Fig. 2 and Fig. 8 | `state_landings` rows (quarter set) | TN annual 2010–2024: 5.09, 6.31, 6.45, 6.88, 6.66, 7.09, 7.07, 6.55, 7.02, **7.75 (2019 peak)**, 5.59, 5.62, 7.22, 5.65, 6.79 lakh t. PY: 0.11 … **0.79 (2015 peak)** … 0.53 lakh t. Mark quarterly values as "read from chart, approximate" |
| 04 | `04_landing_reports.py` | *Marine Fish Landings in India 2024/2025* PDFs | More `state_landings` rows | Use `pdfplumber` to find the state × resource tables, and any quarter or month tables |
| 05 | `05_seed_species.py` | (a) species implied by CMFRI groups, (b) ZSI OP 216 checklist, (c) the literature CSV, (d) the top GBIF/OBIS species | `interim/species_candidates.csv` | Union of names. Expect 300+ raw names |
| 06 | `06_worms_match.py` | species_candidates | `processed/species.csv` (accepted name, AphiaID, family, order) | WoRMS `AphiaRecordsByMatchNames` in batches of 50. Map synonyms to accepted names. Write unmatched names to `interim/unmatched.csv` for manual review |
| 07 | `07_fishbase.py` | species.csv | `processed/species_facts.csv`, `interim/fishbase_names.csv` | Load the FishBase parquet tables (`species`, `comnames`, `ecology`, `morphdat`) with duckdb. Join on genus + species. Pull Length, DepthRange, DemersPelag, Importance, and common names where `Language IN ('English','Tamil')` |
| 08 | `08_gbif_obis.py` | Coast polygon (WKT), taxon keys looked up at runtime through GBIF `/v1/species/match` | `raw/gbif/*.zip`, `raw/obis/*.csv`, then `interim/occ_points.parquet` | GBIF async download (credentials from `.env`); OBIS by geometry. Keep species-level records with a date. Deduplicate on (species, date, rounded lat/lon to 0.01°) |
| 09 | `09_assign_locations.py` | occ_points, locations | `processed/occurrences_gbif_obis.csv` | Haversine distance to each location. Assign to the nearest location **only if within `radius_km`**. Month comes from eventDate. Aggregate to (species, location, month, year, source) with `record_count`. evidence_type = `occurrence_record`, confidence = `medium` (or `low` if coordinateUncertainty > 10 km) |
| 10 | `10_literature.py` | `data/manual/literature_records.csv` (hand-curated from CMFRI eprints) | `processed/occurrences_lit.csv` | Columns: `scientific_name, location_slug, month, year, evidence_type, source_code, page_ref, notes`. Validate every name against species.csv |
| 11 | `11_checklists.py` | ZSI OP 216 (keyed or parsed) | `processed/occurrences_checklist.csv` | month = NULL, evidence_type = `checklist`, locations = puducherry and karaikal |
| 12 | `12_tamil_names.py` | fishbase_names (Tamil), Gurusamy 1994, ZSI OP 56, `data/manual/tamil_names_field.csv` | `processed/species_names.csv` | Priority: **field_verified > Gurusamy > ZSI > FishBase**. Keep every variant as a row. One preferred name per lang. Store a `ta_latn` romanised form too (e.g. Vanjiram = *Scomberomorus commerson*) |
| 13 | `13_images.py` | species.csv | `static/img/species/*.webp`, `processed/images.csv` | Wikimedia Commons search by scientific name; iNaturalist research-grade photos with CC licence as fallback. Pillow resizes to a 320 px thumb (≤ 25 KB) and a 900 px medium (≤ 90 KB) webp. **Reject any photo without a licence** |
| 14 | `14_conservation.py` | species.csv, IUCN token, `data/manual/wpa_schedule1.csv` | `processed/conservation.csv` | IUCN v4 by scientific name; WPA Schedule I list keyed by hand from the gazette |
| 15 | `15_features.py` | FishBase morphology + `data/manual/features.csv` | Adds body_shape, dominant_colour, has_spots_or_bars, identifying_features_en/ta | Fill by hand for the top 100 species (about 2 hours) |
| 16 | `16_qa.py` | All processed CSVs | `reports/qa_report.md` | Checks in §3. **Fails the run** if critical checks fail |
| 17 | `load_db.py` | processed CSVs | MySQL | Order: sources, locations, resource_groups, species, names, images, conservation, occurrences, state_landings, ban periods. Upserts, inside one transaction. Writes `data_meta.data_version = YYYYMMDD.N` |

## 2. Coast polygon for GBIF/OBIS
A simple polygon hugging the coast is enough: a 30 km sea-side buffer from Pulicat to Colachel. It is drawn by hand on geojson.io and saved as `data/manual/coast_buffer.wkt`.

Rough bounding box: lat 7.9–13.6, lon 76.9–80.6. Clip land-only points by requiring `depth` > 0 or a distance from a coastline point. Simpler alternative: keep a point if it falls inside any location radius (script 09 already does this).

## 3. QA checklist (`16_qa.py`)
| Check | Rule | Severity |
|---|---|---|
| Duplicate species | `scientific_name` unique after WoRMS normalisation | Critical |
| Synonyms | No `species` row is a WoRMS synonym | Critical |
| Orphan occurrences | Every occurrence has a valid species, location and source | Critical |
| Month range | 1–12 or NULL | Critical |
| Source coverage | 100% of rows have a source_id | Critical |
| Image licence | 100% of images have author + licence | Critical |
| Landing totals | The group sum equals the PDF total (±5 t, since CMFRI rounds its totals) for each CMFRI year | Critical |
| Spelling variants | Fuzzy match (rapidfuzz ≥ 92) between species names that differ, written to a report for review | Warning |
| Tamil coverage | % of species with a preferred `ta` name | Info (target ≥ 60%) |
| Image coverage | % of species with a primary image | Info (target ≥ 70%) |
| Month coverage | Per location: months with ≥ 1 documented species | Info (target ≥ 6/12) |
| Outliers | An occurrence_record of a deep-sea species (depth_min > 200 m) at a nearshore centre | Warning (likely a coordinate error) |

## 4. Manual curation workflow (the part that creates the real value)
1. **Literature mining (Days 3–5, about 2–3 h/day).** Search CMFRI eprints per location. For each paper that reports month-wise catches, add one row per species × month to `literature_records.csv`, with the page or table number. Aim for **≥ 3 papers per location**.
2. **Tamil names.** Key in the Gurusamy names for all seeded species. Mark conflicts with FishBase.
3. **Field verification (Week 4, Karaikal harbour, early morning auction).**
   - Print species cards (photo + scientific name).
   - Ask 3–5 fishers or traders for the local name.
   - Record the agreement count.
   - Photograph the catch with a date.
   - Get verbal consent and avoid identifiable faces.
   - Mark matching names `field_verified=TRUE`. Add photos as `field_observation` rows.
4. **Expert review.** Send `qa_report.md` and the top 50 species list to Dr. Kumaran, or to a CMFRI Karaikal or Chennai scientist if reachable.

## 5. Admin CSV import (keeps data growing after the internship)
The admin panel accepts the same CSV formats as `data/manual/*.csv`. It validates them with the same functions as `16_qa.py` (shared module `pipeline/validators.py`) and shows a preview before committing.
