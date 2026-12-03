# 05: Features Beyond the Paper

The proposal describes a search-and-display app. The features below make Fish Connect:
- **useful to fishers** (Tamil, voice, offline, legal awareness)
- **credible to scientists** (evidence and sources)
- **impressive in a demo** (map, heatmap, installable app)

Effort: S < 0.5 day, M ≈ 1 day, L ≈ 2+ days.

## A. Built into the 4-week prototype
| # | Feature | Why it matters | How | Effort |
|---|---|---|---|---|
| A1 | **Tamil / English UI toggle** | The paper asks for Tamil names, but fishers need the *whole UI* in Tamil | `static/i18n/{en,ta}.json`, a `data-i18n` attribute on elements, the choice saved in localStorage, `lang` sent to the API | M |
| A2 | **Evidence badges and citations** on every record | Turns "trust me" into "here is the source". This is the core differentiator | Badge colour per evidence_type. Tooltip shows source title, year and link. A "How we know this" modal | S |
| A3 | **"Documented" vs "known from area"** split | Honest handling of missing months (paper requirement C3) | Two lists from the API (doc 03 §5) | S |
| A4 | **Interactive map picker** | Faster than a dropdown, visual, good for a demo | Leaflet markers sized by species count. Clicking opens the location page | M |
| A5 | **Fuzzy search on any name** | Users know "Vanjiram" or "வஞ்சிரம்", not *Scomberomorus commerson* | rapidfuzz across ta, ta_latn, en and scientific names. Tolerates typos | M |
| A6 | **Seasonality heatmap** (12 months × 10 locations) per species | Shows *when and where* at a glance | Chart.js matrix plugin. Colour = record count. Grey = no data (not zero) | M |
| A7 | **State landings charts** | Uses the CMFRI data you already have: 15-year trend, quarterly pattern, resource-group landings for the species' group | Chart.js line and bar charts from `state_landings` | S |
| A8 | **Offline location packs** | Fishers at sea or in villages often have weak signal | "Download Karaikal for offline" saves JSON to IndexedDB and images to Cache Storage, with a "Saved on 12 Jan" stamp (doc 06) | L |
| A9 | **Protected-species warning** | Legal and ecological responsibility. Shows maturity | A red banner "Protected under Schedule I of the Wildlife (Protection) Act. Do not catch, keep or sell", plus IUCN category chip | S |
| A10 | **Fishing-ban season banner** | Explains why April–June records dip (the MFIS 265 paper notes this) and informs users | `fishing_ban_periods` per coast. The banner shows when the selected month falls in the ban. East and West coast differ (Colachel is on the west coast) | S |
| A11 | **🔊 Tamil name pronunciation** | Helps low-literacy users and learners | Web Speech API `speechSynthesis` with `lang='ta-IN'`. Falls back silently if no Tamil voice is installed | S |
| A12 | **Identify by features** | "I caught a silver, long fish with yellow fins. What is it?" | 3–4 tap questions (shape, colour, spots/bars, fins), filtered within the selected location's species. Rule-based, no ML | M |
| A13 | **Admin panel + CSV import + sightings moderation** | Data keeps growing after the internship. The paper says "designed so that more locations and records can be added later" | Flask-Login, Bootstrap tables, validators shared with the pipeline | L |
| A14 | **Marine conditions card** | Practical context next to the fish list | Browser calls the Open-Meteo Marine API for wave height and swell at the location lat/lon. Bold disclaimer: "Not a safety service. Follow IMD/INCOIS warnings" | S |
| A15 | **INCOIS PFZ deep link** | Connects to the official advisory without duplicating it | "Today's fishing-zone advisory (INCOIS)" button per sector | S |
| A16 | **Shareable species card** | Word of mouth through WhatsApp | Web Share API (`navigator.share`) with a URL. Open Graph meta tags give a preview image | S |
| A17 | **Sources page and open data download** | Academic credibility. Others can reuse your curated data | `/sources` lists citations. `/download/fish_connect_records.csv` exports curated records (respecting licences) | S |
| A18 | **Accessibility and low-bandwidth mode** | Cheap phones and slow networks | Large-text toggle, high contrast, "images off" toggle, lazy-loaded webp thumbs | S |

## B. Stretch, if Week 3 or Week 4 has slack
| # | Feature | How | Effort |
|---|---|---|---|
| B1 | **Public sightings form** (photo + location + date, moderated) | `POST /api/sightings`; approved sightings become `field_observation` rows | M |
| B2 | **Compare two locations** | Venn-style lists: species only at A, only at B, at both | S |
| B3 | **"This month near me"** | Geolocation API finds the nearest location and auto-selects the current month | S |
| B4 | **QR posters for harbours** | Printable A4 poster per location with a QR code to its page, for the demo and for real use | S |
| B5 | **Species quiz / learning mode** | Flashcards (photo → name) for students and new fishers | M |
| B6 | **Data coverage dashboard** | Admin view: months × locations coverage grid, Tamil-name %, image %. Shows where to collect next | S |
| B7 | **Android app via TWA** | Bubblewrap wraps the PWA as a Play-Store-ready APK, with no separate codebase | M |

## C. Future scope (write in the report; do not build now)
| # | Idea | Prerequisite |
|---|---|---|
| C1 | **Fish image identification (ML)** | About 100+ labelled local photos per species. Fine-tune a small model (e.g. MobileNet/EfficientNet). Run it in the browser with TF.js / ONNX for offline ID. Harbour photos collected during the internship are the seed dataset |
| C2 | **Catch-availability prediction** | Monthly species landings (NMFDC) + SST and chlorophyll (INCOIS/Copernicus). Kept separate from observed records, as the paper says |
| C3 | **More languages and states** | Malayalam, Telugu: the schema already supports `lang`. Kerala and AP locations |
| C4 | **Market price tracker** | A reliable price feed (none public yet). Could come from crowd-sourced auction prices |
| C5 | **Voice search in Tamil** | Web Speech recognition `ta-IN` (Chrome) |
| C6 | **Integration with CMFRI FCSA / Thoondil** | Formal partnership; data sharing agreements |
| C7 | **Climate-shift indicator** | Long-term occurrence trends per species (e.g. the *Odonus niger* surges that MFIS 265 reports in 2014, 2019 and 2023–24) |

## D. Why this beats the paper's uniqueness claim
The paper claims "location + month + species profile + offline". With A1–A18, Fish Connect also offers:
1. **Evidence-graded, source-linked records.** Most fisher apps give advisories, not provenance.
2. **A bilingual, voice-assisted, offline-first design** aimed at fishers rather than researchers.
3. **Legal awareness**: protected species and ban seasons.
4. **An open, curated, citable dataset**, which is a research contribution in itself.
