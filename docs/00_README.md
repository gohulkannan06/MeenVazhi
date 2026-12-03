# Fish Connect: Execution Plan

**Project:** Fish Connect, a location-based marine fish species information system
**Proposed by:** Gohula Kannan K · **Mentor:** Dr. Kumaran, NIT Puducherry, Karaikal
**Build window:** 4 weeks (internship)
**Target:** a *working prototype* that is deployed, installable, works offline, bilingual and backed by real sourced data. A bare MVP is not the target.

---

## The idea in one paragraph
A user picks a **coastal location** (on a map or from a list) and a **month**. Fish Connect shows the fish species **documented** there for that month, each with:
- Tamil, English and scientific names
- a photo
- identifying features
- a conservation flag
- the **source of every record**

It is a Progressive Web App (PWA): it installs to the home screen and keeps a downloaded location pack readable offline. Every record states how we know it (landing data, scientific occurrence, published checklist or field observation). A past record is never presented as a promise that the fish is there today.

## How to read this folder
| # | File | Read it when |
|---|---|---|
| 01 | [01_PROJECT_ANALYSIS.md](01_PROJECT_ANALYSIS.md) | First: what the proposal commits to, its gaps, and the scope decisions |
| 02 | [02_DATASET_SOURCES.md](02_DATASET_SOURCES.md) | Before collecting any data: every source, link, access method, licence, and the email templates |
| 03 | [03_ARCHITECTURE_AND_DATABASE.md](03_ARCHITECTURE_AND_DATABASE.md) | Before writing code: architecture, folder layout, full MySQL schema, API spec |
| 04 | [04_DATA_PIPELINE.md](04_DATA_PIPELINE.md) | Week 1: Python/pandas scripts that turn raw sources into clean database rows |
| 05 | [05_FEATURES_BEYOND_THE_PAPER.md](05_FEATURES_BEYOND_THE_PAPER.md) | To see what makes this more than the proposal |
| 06 | [06_PWA_AND_OFFLINE.md](06_PWA_AND_OFFLINE.md) | Week 3: installable app, service worker, IndexedDB offline packs |
| 07 | [07_4_WEEK_EXECUTION_PLAN.md](07_4_WEEK_EXECUTION_PLAN.md) | **Every day:** the day-by-day schedule with deliverables |
| 08 | [08_TESTING_AND_DEPLOYMENT.md](08_TESTING_AND_DEPLOYMENT.md) | Weeks 3–4: tests, Lighthouse audit, hosting |
| 09 | [09_RISKS_AND_MITIGATIONS.md](09_RISKS_AND_MITIGATIONS.md) | When something goes wrong |
| 10 | [10_REPORT_AND_DEMO.md](10_REPORT_AND_DEMO.md) | Week 4: internship report outline, demo script, comparison with existing apps |

## Key decisions (summary)
1. **No public dataset gives species × landing centre × month directly.** Fish Connect builds that table itself from several sources. Each row carries an **evidence type**, a **source** and a **confidence** (see 01 and 04).
2. **v1 covers 10 locations:**
   - Chennai (Kasimedu), Pulicat, Cuddalore, Puducherry, Karaikal
   - Nagapattinam, Mandapam–Rameswaram, Thoothukudi, Kanyakumari, Colachel
3. **Species facts** come from FishBase and WoRMS. **Tamil names** come from CMFRI/ZSI literature and are **checked in person at Karaikal fishing harbour**.
4. **Stack:**
   - Server: Flask + SQLAlchemy + MySQL 8
   - Pages: Jinja + Bootstrap 5 + vanilla JS
   - Map and charts: Leaflet, Chart.js
   - Offline: service worker + IndexedDB
   - Data work: pandas
   - Hosting: PythonAnywhere (free MySQL + HTTPS)
5. **Beyond the paper**, built into the prototype:
   - Tamil/English UI
   - map-based location picker
   - fuzzy search across all three name types
   - seasonality heatmap
   - evidence badges
   - offline location packs
   - protected-species warnings
   - fishing-ban banner
   - Tamil text-to-speech
   - identify-by-features filter
   - admin panel with CSV import
   - marine weather card
   - shareable species cards

## Data you have already downloaded (`KNOWLEGDE BASE/DATA/`)
| File | Used for |
|---|---|
| `MFIS_265_Eldho Varghese.pdf` | TN and Puducherry 2010–2024 trends, quarterly seasonality, major resources (state-level charts and context text) |
| `MARINE FISH LANDING TN 2013/2016/2017/2018.pdf`, `MARINE FISH LANDING PY 2015.pdf` | Landings in tonnes for CMFRI's 83 resource groups. These seed the `resource_groups` and `state_landings` tables |
| `Marine Fish Landings in India - 2024.pdf`, `- 2025.pdf` | State and resource-group landings for recent years, plus any month-wise or zone-wise tables (parse with pdfplumber) |
| `Marine_Fisheries_Census_2016_Tamil_Nadu_…pdf`, `PUDUCHERRY Marine Fisheries Census India 2016.pdf` | Official landing-centre and fishing-village lists by district, used to pick and describe locations |

**Still to obtain:**
- ZSI Occasional Paper 216 (Pondicherry and Karaikal fishes)
- Gurusamy's paper on vernacular names of Tamil Nadu fishes
- TN Fisheries at a Glance 2023-24

The links are in [02](02_DATASET_SOURCES.md).

## Day 1 top three actions
1. Send the **CMFRI NMFDC data-request email**, through or with Dr. Kumaran. The template is in 02, §6.
2. Install **Python 3.12, MySQL 8 and Git**. Create the `fish-connect` repo (07, Day 1). Python is not currently installed on this PC.
3. Create free **GBIF** and **IUCN Red List** accounts. Put the credentials in a `.env` file and never commit them.
