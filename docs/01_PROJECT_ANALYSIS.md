# 01: Project Analysis

## 1. What the proposal commits to
| # | Commitment in the paper | Where it lands in this plan |
|---|---|---|
| C1 | Select a coastal location and a month, then see the recorded species | Core search page, API `/api/locations/<id>/species?month=` |
| C2 | Species profile: Tamil, English and scientific name, image, identifying features | Species page, tables `species`, `species_names`, `images` |
| C3 | Clearly show "data unavailable" and never imply the species is absent | "No documented record for this month" state, plus evidence tiers |
| C4 | Month-wise view and simple charts from historical data, with no guarantee implied | Seasonality heatmap, state landings charts, disclaimer text |
| C5 | Habitat, depth and fishing method only when reliably sourced | Nullable fields, each with a `source_id` |
| C6 | Start with Tamil Nadu and Puducherry, expandable later | `locations` table with `state` and `coast`; nothing hard-coded |
| C7 | PWA with manifest, service worker, Cache Storage and IndexedDB, offline data, and a last-updated date | Doc 06 |
| C8 | HTML, CSS, Bootstrap, JS, Flask, MySQL, Pandas, Chart.js, Git/GitHub | Doc 03 |
| C9 | Store the source of each record so it can be checked | `sources` table; every row links to one |
| C10 | Check for duplicates, spelling variants and missing values | Doc 04, QA checklist |
| C11 | Compare with Thoondil, MACHLI and Fisher Friend from official sources | Doc 10 |

## 2. Gaps and ambiguities, and how this plan resolves them
| Gap | Why it matters | Resolution |
|---|---|---|
| **The data does not exist in the needed shape.** Public CMFRI data is annual, state-level and by *resource group* (e.g. "Other sardines"), not by species × landing centre × month. | Without this, the core feature (C1) is empty. | Build the table from several **evidence tiers** (§4). Request month-wise data from CMFRI NMFDC on Day 1. |
| "Location" is undefined: district, harbour or village? | It decides the data granularity. | A location is a **fishing harbour or landing centre with a lat/lon and a radius** (default 25 km). Point records within the radius are assigned to it. |
| Tamil names vary by district, and one Tamil name can cover several species. | Users may match the wrong fish. | A `species_names` table allows many names per species, each with a source and a `field_verified` flag. Search shows the scientific name next to every hit. |
| Image licensing is not addressed. | Copyright risk once deployed. | Store only CC-licensed or own photos, with licence and author. FishBase images are linked only where their terms allow. |
| Protected species are not mentioned. | An info app must not encourage catching Schedule I species. | A `conservation_status` table and a red "Protected: do not catch or sell" banner. |
| Fishing-ban season is not mentioned. | It is directly relevant to "what is caught in month X". | A ban-period banner per coast, which also explains landing dips in Apr–Jun (as the MFIS 265 paper notes). |
| The MACHLI app cannot be verified. | The paper says to check official sources. | Flagged in doc 10. Confirm or drop it. |
| No users or roles are defined. | Data entry needs a path. | Public users are read-only. An **admin** curates data and approves sightings. |

## 3. Scope decisions for v1
### 3.1 Locations (10)
Coordinates are approximate harbour positions. Confirm each on OpenStreetMap on Day 2.

| slug | Name | District | State | Coast | Lat | Lon | Why |
|---|---|---|---|---|---|---|---|
| chennai-kasimedu | Chennai (Kasimedu FH) | Chennai | TN | East | 13.123 | 80.296 | Largest TN harbour, well studied |
| pulicat | Pulicat (Pazhaverkadu) | Tiruvallur | TN | East | 13.416 | 80.318 | Lagoon-sea interface, distinct species |
| cuddalore | Cuddalore FH | Cuddalore | TN | East | 11.710 | 79.775 | Major mid-coast harbour |
| puducherry | Puducherry FH (Thengaithittu) | Puducherry | PY | East | 11.910 | 79.830 | Union Territory focus |
| karaikal | Karaikal FH | Karaikal | PY | East | 10.930 | 79.845 | **Home base, used for field validation** |
| nagapattinam | Nagapattinam FH | Nagapattinam | TN | East | 10.770 | 79.850 | Palk Bay boundary, high landings |
| mandapam-rameswaram | Mandapam / Rameswaram | Ramanathapuram | TN | East | 9.285 | 79.130 | Gulf of Mannar and Palk Bay, CMFRI regional centre |
| thoothukudi | Thoothukudi FH | Thoothukudi | TN | East | 8.800 | 78.160 | Gulf of Mannar, many CMFRI studies |
| kanyakumari | Kanyakumari | Kanyakumari | TN | East | 8.080 | 77.550 | Meeting point of three seas |
| colachel | Colachel FH | Kanyakumari | TN | **West** | 8.175 | 77.255 | West-coast ban season, deep-sea fleet |

### 3.2 Species
- **Target:** about 150–250 species, the commercially important ones first. Seed list:
  1. species named in the CMFRI landing tables (seer fishes, tunnies, mackerel, sardines and so on)
  2. ZSI OP 216 (Pondicherry and Karaikal)
  3. the top GBIF/OBIS species per location
- Finfish first. Crabs, shrimps and cephalopods come as a stretch, because the CMFRI data covers them and fishers care about them.

### 3.3 Out of scope for the 4 weeks
- ML catch prediction
- ML image recognition
- live market prices
- native Android app
- states beyond TN and Puducherry

These are listed in doc 05 as future scope.

## 4. The evidence model (core design idea)
Each `occurrences` row = (species, location, month, year?, **evidence_type**, **source**, **confidence**).

| evidence_type | Meaning | Typical source | Month known? | Confidence |
|---|---|---|---|---|
| `landing_record` | Species recorded in landings at or near this centre in this month | CMFRI papers on specific landing centres, NMFDC data (if granted) | Yes | High |
| `literature` | A peer-reviewed or institutional paper reports the species at this location (and month) | CMFRI eprints, JMBAI, ZSI | Sometimes | High or medium |
| `occurrence_record` | A dated, geo-referenced specimen or observation inside the location radius | GBIF, OBIS, iNaturalist (research grade) | Yes | Medium |
| `checklist` | Listed for the area with no month given | ZSI OP 216, regional checklists | **No** | Medium |
| `field_observation` | Seen and photographed by the project team or an approved user | Karaikal harbour visits, sightings form | Yes | Medium, after moderation |

**How the UI uses the evidence types**

The month view has two sections:
1. **"Documented in [Month]"**: rows with that month.
2. **"Known from this area, month not documented"**: checklist rows.

If both are empty, the page shows **"No documented records for this month yet. This does not mean the species is absent."** This satisfies C3.

**State landings**

State-level landings (CMFRI tables) are **never** shown as location records. They appear only in charts and context text ("Seer fishes: 7,294 t landed in Tamil Nadu in 2018, CMFRI"), linked to a species through its resource group.

## 5. Success criteria (definition of "working prototype")
1. Deployed on HTTPS. It installs as an app on Android Chrome and on desktop.
2. 10 locations and at least 150 species, each with at least a scientific and an English name. At least 60% have a verified Tamil name, and at least 70% have a licensed image.
3. For every location, at least 6 of 12 months have at least one documented species. If that isn't reached, the gap is shown honestly.
4. Every displayed record has a clickable source citation.
5. A downloaded location pack works in **airplane mode**: species list, profiles and thumbnails.
6. Tamil/English toggle covers 100% of UI strings.
7. Lighthouse scores: PWA installable, Performance ≥ 80 on mobile, Accessibility ≥ 90.
8. A pytest suite passes, covering API endpoints and the pipeline transforms.
9. The mentor demo runs without errors. The report draft is complete.
