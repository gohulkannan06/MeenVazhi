# 03: Architecture, Database and API

## 1. Tech stack
| Layer | Choice | Version (pin in requirements.txt) | Why |
|---|---|---|---|
| Language | Python | 3.12 | Paper choice; pandas ecosystem |
| Web framework | Flask (app factory + Blueprints) | 3.x | Paper choice, simple |
| ORM and migrations | Flask-SQLAlchemy + Flask-Migrate (Alembic) | 3.x / 4.x | Schema changes without hand-written SQL |
| DB driver | PyMySQL | 1.x | Pure Python, easy on Windows and PythonAnywhere |
| Database | MySQL | 8.0+ | Paper choice; `utf8mb4` for Tamil |
| Templates | Jinja2 (server-rendered) + vanilla JS for interactivity | – | SEO and fast first load; the JSON API serves offline use |
| UI | Bootstrap | 5.3 | Paper choice, responsive |
| Map | Leaflet + OpenStreetMap tiles | 1.9 | Free, light |
| Charts | Chart.js (+ `chartjs-chart-matrix` for the heatmap) | 4.x | Paper choice |
| Offline | Service worker (hand-written), Cache Storage, IndexedDB through `idb` | idb 8 | Paper choice |
| Search | rapidfuzz (server) over an in-memory name index | 3.x | Tamil, English and scientific fuzzy match |
| Admin | Flask-Login + custom Bootstrap pages (or Flask-Admin) | – | Data curation, sighting moderation |
| Data pipeline | pandas, requests, pdfplumber, duckdb (FishBase parquet), pygbif, pyobis | – | Doc 04 |
| Tests | pytest, pytest-flask | – | Doc 08 |
| Tooling | Git + GitHub, VS Code / Antigravity, Docker (optional, for local MySQL) | – | – |

## 2. System architecture
```mermaid
flowchart LR
  subgraph Browser["Browser / Installed PWA"]
    UI["Jinja pages + Bootstrap<br/>Leaflet map, Chart.js"]
    SW["Service Worker"]
    CS[("Cache Storage<br/>app shell, images")]
    IDB[("IndexedDB<br/>offline location packs")]
    UI <--> SW
    SW <--> CS
    UI <--> IDB
  end
  subgraph Server["Flask app (PythonAnywhere)"]
    WEB["web blueprint<br/>HTML pages"]
    API["api blueprint<br/>JSON REST"]
    ADM["admin blueprint<br/>login, CRUD, CSV import, moderation"]
    SRCH["search index<br/>rapidfuzz"]
  end
  DB[("MySQL 8<br/>fish_connect")]
  subgraph Offline["Offline data pipeline (your PC)"]
    RAW["raw sources<br/>CMFRI PDFs, GBIF, OBIS,<br/>FishBase, WoRMS, iNat"]
    ETL["pipeline/*.py<br/>pandas"]
    SEED["data/processed/*.csv"]
    RAW --> ETL --> SEED
  end
  SW <--> WEB
  SW <--> API
  WEB --> DB
  API --> DB
  ADM --> DB
  API --> SRCH
  SEED -->|load_db.py| DB
  UI -.->|direct, CORS| OM["Open-Meteo Marine API"]
  UI -.->|link out| INC["INCOIS PFZ"]
```

## 3. Repository layout
```
fish-connect/
├── app/
│   ├── __init__.py            # create_app(), registers blueprints
│   ├── config.py              # Dev/Test/Prod configs, reads .env
│   ├── extensions.py          # db, migrate, login_manager
│   ├── models.py              # SQLAlchemy models (mirror §4)
│   ├── services/
│   │   ├── search.py          # build and query the fuzzy name index
│   │   ├── seasonality.py     # month × location matrices
│   │   └── offline_pack.py    # builds per-location JSON packs
│   ├── api/routes.py          # /api/*
│   ├── web/routes.py          # /, /location/<slug>, /species/<id>, /map, /about, /sources
│   ├── admin/routes.py        # /admin/*
│   ├── templates/             # base.html, index.html, location.html, species.html, ...
│   ├── static/
│   │   ├── css/app.css
│   │   ├── js/{app.js, i18n.js, offline.js, map.js, charts.js, identify.js, tts.js}
│   │   ├── i18n/{en.json, ta.json}
│   │   ├── icons/             # PWA icons 192, 512, maskable
│   │   ├── img/species/       # downloaded licensed images (thumb + medium)
│   │   └── manifest.webmanifest
│   └── sw.js                  # served at /sw.js by a route (root scope)
├── pipeline/                  # doc 04
├── data/
│   ├── raw/                   # gitignored: API dumps, PDFs
│   ├── interim/
│   ├── processed/             # clean CSVs, committed (small)
│   └── manual/                # hand-curated CSVs: literature rows, Tamil names
├── migrations/
├── tests/
├── .env.example               # DATABASE_URL, SECRET_KEY, GBIF_USER, GBIF_PWD, IUCN_TOKEN
├── requirements.txt
├── docker-compose.yml         # optional local MySQL
├── wsgi.py
└── README.md
```

## 4. Database schema (MySQL 8)
### 4.1 ER overview
```mermaid
erDiagram
  sources ||--o{ occurrences : cites
  sources ||--o{ species_names : cites
  sources ||--o{ state_landings : cites
  sources ||--o{ images : credits
  locations ||--o{ occurrences : at
  species ||--o{ occurrences : of
  species ||--o{ species_names : has
  species ||--o{ images : has
  species ||--o| conservation_status : has
  resource_groups ||--o{ species : groups
  resource_groups ||--o{ state_landings : measures
  locations ||--o{ sightings : at
  species ||--o{ sightings : of
```

### 4.2 DDL
```sql
CREATE DATABASE IF NOT EXISTS fish_connect
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE fish_connect;

-- Every fact in the system points to one of these.
CREATE TABLE sources (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code          VARCHAR(60)  NOT NULL UNIQUE,      -- e.g. CMFRI_MFIS265_2025, GBIF_DL_10.15468-dl.xxxx
  title         VARCHAR(500) NOT NULL,
  authors       VARCHAR(500),
  publisher     VARCHAR(200),
  pub_year      SMALLINT,
  url           VARCHAR(1000),
  doi           VARCHAR(200),
  source_type   ENUM('publication','dataset','api','checklist','field','expert','government') NOT NULL,
  licence       VARCHAR(100),
  citation      TEXT,
  accessed_on   DATE,
  notes         TEXT
) ENGINE=InnoDB;

CREATE TABLE locations (
  id             SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  slug           VARCHAR(60)  NOT NULL UNIQUE,
  name_en        VARCHAR(120) NOT NULL,
  name_ta        VARCHAR(120),
  district       VARCHAR(80)  NOT NULL,
  state          ENUM('Tamil Nadu','Puducherry') NOT NULL,
  coast          ENUM('East','West') NOT NULL DEFAULT 'East',
  incois_sector  VARCHAR(40),                       -- 'Tamil Nadu North' / 'Tamil Nadu South'
  location_type  ENUM('fishing_harbour','landing_centre','region') NOT NULL,
  latitude       DECIMAL(9,6) NOT NULL,
  longitude      DECIMAL(9,6) NOT NULL,
  radius_km      DECIMAL(5,1) NOT NULL DEFAULT 25.0,
  description_en TEXT,
  description_ta TEXT,
  is_active      BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

-- CMFRI's 83 standard landing categories (from the TN/PY landing tables)
CREATE TABLE resource_groups (
  id          SMALLINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  cmfri_no    TINYINT UNSIGNED,
  name        VARCHAR(80) NOT NULL UNIQUE,          -- 'Seer fishes', 'S. commersoni', 'Oil sardine'
  parent_id   SMALLINT UNSIGNED NULL,               -- 'S. commersoni' -> 'SEER FISHES'
  assemblage  ENUM('Pelagic','Demersal','Crustacea','Mollusca','Other'),
  CONSTRAINT fk_rg_parent FOREIGN KEY (parent_id) REFERENCES resource_groups(id)
) ENGINE=InnoDB;

CREATE TABLE species (
  id                     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  scientific_name        VARCHAR(150) NOT NULL UNIQUE,   -- WoRMS accepted name
  authority              VARCHAR(150),
  aphia_id               INT UNSIGNED UNIQUE,
  fishbase_spec_code     INT UNSIGNED,
  gbif_taxon_key         INT UNSIGNED,
  family                 VARCHAR(80),
  order_name             VARCHAR(80),
  taxon_group            ENUM('finfish','shark_ray','crustacean','cephalopod','other') NOT NULL DEFAULT 'finfish',
  resource_group_id      SMALLINT UNSIGNED,
  max_length_cm          DECIMAL(6,1),
  depth_min_m            SMALLINT,
  depth_max_m            SMALLINT,
  habitat                VARCHAR(60),               -- FishBase DemersPelag: 'reef-associated', 'pelagic-neritic'...
  identifying_features_en TEXT,
  identifying_features_ta TEXT,
  body_shape             VARCHAR(30),               -- for identify-by-features: 'fusiform','compressed','elongate','flat','eel-like'
  dominant_colour        VARCHAR(30),
  has_spots_or_bars      BOOLEAN,
  fishery_importance     VARCHAR(60),               -- FishBase 'Importance'
  facts_source_id        INT UNSIGNED,
  created_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_sp_rg  FOREIGN KEY (resource_group_id) REFERENCES resource_groups(id),
  CONSTRAINT fk_sp_src FOREIGN KEY (facts_source_id)  REFERENCES sources(id),
  INDEX idx_sp_family (family)
) ENGINE=InnoDB;

-- Many names per species and language; local names vary by district.
CREATE TABLE species_names (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  species_id      INT UNSIGNED NOT NULL,
  lang            ENUM('ta','en','ta_latn','ml','te','other') NOT NULL,  -- ta_latn = Tamil name in English letters ("Vanjiram")
  name            VARCHAR(150) NOT NULL,
  is_preferred    BOOLEAN NOT NULL DEFAULT FALSE,
  region_note     VARCHAR(120),                     -- 'Karaikal', 'Kanyakumari usage'
  field_verified  BOOLEAN NOT NULL DEFAULT FALSE,   -- confirmed at harbour
  source_id       INT UNSIGNED,
  CONSTRAINT fk_sn_sp  FOREIGN KEY (species_id) REFERENCES species(id) ON DELETE CASCADE,
  CONSTRAINT fk_sn_src FOREIGN KEY (source_id)  REFERENCES sources(id),
  UNIQUE KEY uq_sn (species_id, lang, name),
  INDEX idx_sn_name (name)
) ENGINE=InnoDB;

-- THE core table: one row = one piece of evidence.
CREATE TABLE occurrences (
  id             BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  species_id     INT UNSIGNED NOT NULL,
  location_id    SMALLINT UNSIGNED NOT NULL,
  month          TINYINT UNSIGNED NULL,             -- NULL = month not documented (checklists)
  year           SMALLINT NULL,
  evidence_type  ENUM('landing_record','literature','occurrence_record','checklist','field_observation') NOT NULL,
  confidence     ENUM('high','medium','low') NOT NULL DEFAULT 'medium',
  source_id      INT UNSIGNED NOT NULL,
  external_ref   VARCHAR(120),                      -- GBIF occurrence key, paper page/table no.
  record_count   INT UNSIGNED NOT NULL DEFAULT 1,   -- aggregated identical records
  quantity_kg    DECIMAL(12,2) NULL,                -- only when the source gives it
  notes          VARCHAR(500),
  created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_month CHECK (month IS NULL OR month BETWEEN 1 AND 12),
  CONSTRAINT fk_oc_sp  FOREIGN KEY (species_id)  REFERENCES species(id),
  CONSTRAINT fk_oc_loc FOREIGN KEY (location_id) REFERENCES locations(id),
  CONSTRAINT fk_oc_src FOREIGN KEY (source_id)   REFERENCES sources(id),
  INDEX idx_oc_loc_month (location_id, month),
  INDEX idx_oc_species (species_id)
) ENGINE=InnoDB;

-- State-level CMFRI landings (charts and context only, never shown as a location record)
CREATE TABLE state_landings (
  id                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  state              ENUM('Tamil Nadu','Puducherry') NOT NULL,
  year               SMALLINT NOT NULL,
  quarter            TINYINT NULL,                  -- 1..4 when available
  month              TINYINT NULL,                  -- 1..12 if NMFDC data arrives
  resource_group_id  SMALLINT UNSIGNED NULL,        -- NULL = state total
  landings_tonnes    DECIMAL(12,1) NOT NULL,
  source_id          INT UNSIGNED NOT NULL,
  CONSTRAINT fk_sl_rg  FOREIGN KEY (resource_group_id) REFERENCES resource_groups(id),
  CONSTRAINT fk_sl_src FOREIGN KEY (source_id) REFERENCES sources(id),
  INDEX idx_sl (state, year, resource_group_id)
) ENGINE=InnoDB;

CREATE TABLE images (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  species_id   INT UNSIGNED NOT NULL,
  file_thumb   VARCHAR(255) NOT NULL,               -- static/img/species/<id>_t.webp (~20 KB)
  file_medium  VARCHAR(255) NOT NULL,               -- static/img/species/<id>_m.webp (~80 KB)
  original_url VARCHAR(1000),
  author       VARCHAR(200) NOT NULL,
  licence      VARCHAR(60)  NOT NULL,               -- 'CC-BY-4.0', 'CC-BY-SA-4.0', 'own'
  source_id    INT UNSIGNED,
  is_primary   BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT fk_im_sp  FOREIGN KEY (species_id) REFERENCES species(id) ON DELETE CASCADE,
  CONSTRAINT fk_im_src FOREIGN KEY (source_id) REFERENCES sources(id)
) ENGINE=InnoDB;

CREATE TABLE conservation_status (
  species_id       INT UNSIGNED PRIMARY KEY,
  iucn_category    ENUM('NE','DD','LC','NT','VU','EN','CR','EW','EX') DEFAULT 'NE',
  iucn_year        SMALLINT,
  wpa_schedule     ENUM('I','II','none') NOT NULL DEFAULT 'none',  -- Wildlife (Protection) Act 1972 (as amended 2022)
  note_en          VARCHAR(500),
  note_ta          VARCHAR(500),
  source_id        INT UNSIGNED,
  CONSTRAINT fk_cs_sp  FOREIGN KEY (species_id) REFERENCES species(id) ON DELETE CASCADE,
  CONSTRAINT fk_cs_src FOREIGN KEY (source_id) REFERENCES sources(id)
) ENGINE=InnoDB;

CREATE TABLE fishing_ban_periods (
  id           TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  coast        ENUM('East','West') NOT NULL,
  start_month  TINYINT NOT NULL, start_day TINYINT NOT NULL,
  end_month    TINYINT NOT NULL, end_day   TINYINT NOT NULL,
  applies_to   VARCHAR(200),                       -- 'Mechanised & motorised trawl boats'
  source_id    INT UNSIGNED NOT NULL,
  CONSTRAINT fk_fb_src FOREIGN KEY (source_id) REFERENCES sources(id)
) ENGINE=InnoDB;

CREATE TABLE sightings (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  species_id    INT UNSIGNED NULL,
  species_text  VARCHAR(150),                      -- free text if the user is unsure
  location_id   SMALLINT UNSIGNED NOT NULL,
  observed_on   DATE NOT NULL,
  photo_path    VARCHAR(255),
  observer_name VARCHAR(100),
  notes         VARCHAR(500),
  status        ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  reviewed_by   INT UNSIGNED NULL,
  created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_si_sp  FOREIGN KEY (species_id)  REFERENCES species(id),
  CONSTRAINT fk_si_loc FOREIGN KEY (location_id) REFERENCES locations(id)
) ENGINE=InnoDB;

CREATE TABLE admins (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(60) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE data_meta (
  meta_key   VARCHAR(60) PRIMARY KEY,               -- 'data_version', 'last_updated'
  meta_value VARCHAR(255) NOT NULL
) ENGINE=InnoDB;

-- Convenience view used by the month page
CREATE OR REPLACE VIEW v_location_month_species AS
SELECT o.location_id,
       o.month,
       o.species_id,
       s.scientific_name,
       GROUP_CONCAT(DISTINCT o.evidence_type ORDER BY o.evidence_type) AS evidence_types,
       SUM(o.record_count)                                              AS n_records,
       MAX(o.year)                                                      AS latest_year,
       MAX(CASE o.confidence WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END) AS best_confidence
FROM occurrences o
JOIN species s ON s.id = o.species_id
WHERE o.month IS NOT NULL
GROUP BY o.location_id, o.month, o.species_id, s.scientific_name;
```

## 5. REST API (JSON, all GET unless noted)
| Endpoint | Returns | Notes |
|---|---|---|
| `GET /api/meta` | `{data_version, last_updated, counts:{species, locations, occurrences}}` | The PWA compares versions to decide whether a re-sync is needed |
| `GET /api/locations` | List: id, slug, names, lat/lon, coast, species_count | Feeds the map and dropdown |
| `GET /api/locations/<slug>/species?month=7` | `{documented:[…], checklist_only:[…], ban_active:bool, month, location}` | Core query. Each item: id, names (ta/en/sci), thumb, evidence_types, best_confidence, latest_year, protected |
| `GET /api/species/<id>` | Full profile: names[], facts, images[], conservation, resource-group landings, locations[] | `?lang=ta` localises text fields |
| `GET /api/species/<id>/seasonality` | 12 × N-locations matrix of record counts | Heatmap |
| `GET /api/species/search?q=vanjiram` | Top 10 matches with score and the name that matched | rapidfuzz `WRatio`, across ta, ta_latn, en and scientific names |
| `GET /api/identify?shape=fusiform&colour=silver&spots=1&location=karaikal` | Candidate species | Rule-based filter |
| `GET /api/stats/location/<slug>` | Species per month, top families, evidence mix | Location dashboard charts |
| `GET /api/stats/state/<state>` | CMFRI landings time series and quarterly pattern | MFIS 265 data |
| `GET /api/offline-pack/<slug>` | Everything for one location: all months, all its species profiles, image URLs, sources, `data_version` | Typically 100–300 KB JSON plus images |
| `GET /api/sources` | All sources with citations | Sources page |
| `POST /api/sightings` | 201 on success | Multipart (photo). Rate-limited (Flask-Limiter), status `pending` |

**Example: `/api/locations/karaikal/species?month=8`**
```json
{
  "location": {"slug": "karaikal", "name_en": "Karaikal FH", "name_ta": "காரைக்கால்"},
  "month": 8,
  "ban_active": false,
  "documented": [
    {"id": 41, "scientific": "Rastrelliger kanagurta", "en": "Indian mackerel", "ta": "கானாங்கெளுத்தி",
     "thumb": "/static/img/species/41_t.webp", "evidence_types": ["landing_record","occurrence_record"],
     "best_confidence": "high", "latest_year": 2023, "protected": false}
  ],
  "checklist_only": [ ... ],
  "disclaimer": "Records show documented past presence, not guaranteed availability."
}
```

## 6. Pages (server-rendered, Tamil/English)
| Route | Page |
|---|---|
| `/` | Hero, location picker (dropdown + mini map), month picker defaulting to the current month, ban banner, "Install app" button |
| `/location/<slug>?month=` | Species grid with evidence badges, month strip (Jan–Dec), location charts, weather card, "Download for offline" |
| `/species/<id>` | Profile: names with 🔊 Tamil speech, photo carousel with credits, facts, protected banner, seasonality heatmap, CMFRI group landings chart, sources |
| `/map` | Full-screen Leaflet map of locations with species counts |
| `/search` | Search box with live results |
| `/identify` | Step-by-step "identify by features" |
| `/sources` | All citations and licences |
| `/about` | Disclaimer, method, credits, mentor |
| `/offline` | Fallback page served by the service worker |
| `/admin/*` | Login, dashboard, CRUD for species/names/occurrences, CSV import, sightings queue |
