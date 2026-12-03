# 02: Dataset Sources

**Status key:**
- ✅ **Have**: already in `KNOWLEGDE BASE/DATA/`
- ⬇️ **Download**: public file, get it manually
- 🔌 **API**: pulled by a pipeline script
- ✉️ **Request**: needs an email or permission
- 💰 **Paid**
- ⚠️ **Verify**: found in research but the exact endpoint, path or terms must be confirmed before use

Rule: **every source gets a row in the `sources` table** (code, title, URL, licence, access date) *before* any of its data is loaded.

---

## 1. Fish landings and seasonality (CMFRI, the primary Indian authority)
| Source | What it gives | Format | Status | Use in app |
|---|---|---|---|---|
| CMFRI MFIS No. 265 (2025), *Temporal trends and recent patterns in marine fish landings of Tamil Nadu and Puducherry*, [eprints 19888](https://eprints.cmfri.org.in/19888/) | 2010–2024 annual totals, **quarterly** distribution, sector-wise and assemblage-wise splits, major resources (lesser sardines, silverbellies, cephalopods, oil sardine, *Odonus niger*, Indian mackerel, crabs and others) for TN and PY | PDF (charts) | ✅ Have | State trend chart, quarterly seasonality context, "about this coast" text |
| CMFRI TN landings by resource, [2013](https://cmfri.org.in/TN), [2014](https://www.cmfri.org.in/tn2014), [2016](https://cmfri.org.in/tamilnadu2016), [2017](https://cmfri.org.in/tamilnadu2017), [2018](https://cmfri.org.in/tamilnadu2018) | Tonnes for **83 standard resource groups** per year | Web table (saved as PDF) | ✅ Have (2013, 2016–18). ⬇️ 2014 | Seeds the `resource_groups` and `state_landings` tables |
| CMFRI Puducherry landings 2015, [po2015](https://cmfri.org.in/po2015) | Same 83 groups for PY | Web table | ✅ Have | `state_landings` |
| CMFRI statewise 2015, [state2015](https://cmfri.org.in/state2015) | All states, 2015 | Web table | ⬇️ | Optional comparison |
| *Marine Fish Landings in India 2024* ([PDF](https://eprints.cmfri.org.in/19094/1/Marine%20Fish%20Landings%20in%20India%20-%202024.pdf)) and *2025* ([PDF](https://eprints.cmfri.org.in/19715/1/Marine_Fish_Landings_India_2025_Cropped.pdf)) | National and state estimates, resource-wise; often includes state × resource and quarter tables | PDF | ✅ Have | Latest-year `state_landings`; check for monthly or quarterly tables |
| *Marine Fish Landings in India 2022* ([PDF](https://eprints.cmfri.org.in/16883/1/Marine%20Fish%20Landings%20in%20India_2022.pdf)) and 2020 ([PDF](https://eprints.cmfri.org.in/14325/1/Marine%20Fish%20Landings%20in%20India_2020_CMFRI.pdf)) | Earlier years | PDF | ⬇️ Optional | Fills the time series |
| CMFRI [Fish catch estimates page](https://cmfri.org.in/fish-catch-estimates) | Index of all state and year tables | Web | ⬇️ | Find more years |
| **CMFRI NMFDC (National Marine Fishery Resources Data Centre)**, [data summary PDF](https://www.cmfri.org.in/uploads/files/NMFDC%20Data%20Summary.pdf) | Lists **species-wise, month-wise, gear-wise state data** held by CMFRI | Data on request | ✉️ **Request on Day 1** | If granted, becomes high-confidence monthly data. The process and any fee are unconfirmed (⚠️) |
| CMFRI eprints repository, [eprints.cmfri.org.in](https://eprints.cmfri.org.in) | Hundreds of papers on specific landing centres (e.g. "Fishery of X at Chennai FH", "Seasonal abundance of Y off Thoothukudi") with **month-wise** observations | PDF | ⬇️ Search | **Main source of `landing_record` and `literature` rows.** Search terms: *Kasimedu, Cuddalore, Nagapattinam, Karaikal, Pondicherry, Mandapam, Tuticorin/Thoothukudi, Colachel, Pulicat* + *landings / fishery / seasonal* |
| [Krishi ICAR repository](https://krishi.icar.gov.in) | Mirrors CMFRI and ICAR papers, e.g. *Status and prospects of large pelagics fishery in TN and Puducherry* ([record](https://krishi.icar.gov.in/ohs-2.3.1/index.php/record/view/784556)) | PDF | ⬇️ | Literature rows |
| *Marine fish landings in TN and Puducherry during 2016: an overview* ([CGIAR mirror](https://gender.cgiar.org/publications/marine-fish-landings-tamil-nadu-and-puducherry-during-2016-overview)) | Notes that Karaikal gives about 67% of PY landings, plus resource details | PDF | ⬇️ | Context text for Karaikal |

## 2. Locations, landing centres and fishing villages
| Source | What it gives | Status | Use |
|---|---|---|---|
| CMFRI Marine Fisheries Census 2016: Tamil Nadu ([PARI library](https://ruralindiaonline.org/as/library/resource/marine-fisheries-census-2016-tamil-nadu/)) | 575 villages, 349 landing centres, district tables | ✅ Have | Pick and describe locations; Tamil village names |
| CMFRI Marine Fisheries Census 2016: Puducherry ([PDF](https://eprints.cmfri.org.in/17492/2/PUDUCHERRY%20Marine%20Fisheries%20Census%20India%202016.pdf)) | 39 villages, 22 landing centres (PY district 16 villages, 18 centres) | ✅ Have | Same |
| TN Fisheries Dept, *Fisheries at a Glance 2023-24* ([PDF](https://fisheries.tn.gov.in/includes/assets/cms_uploads/pdf/glance/FISHERIES_AT_A_GLANCE_2023-24_9604.pdf)) | 14 fishing harbours, 83 landing centres, 224 landing points; production about 6.37 lakh t | ⬇️ | Location metadata, report intro |
| TN Fisheries Dept, [Marine Fisheries page](https://fisheries.tn.gov.in/MarineFisheries) | Harbour list | ⬇️ | Cross-check harbour names |
| TN Fisheries policy notes ([2024-25](https://cms.tn.gov.in/cms_migrated/document/docfiles/fisheries_e_pn_2024_25.pdf)) | Ban period GO, harbour list, schemes | ⬇️ | Ban-period banner (⚠️ verify the GO) |
| OpenStreetMap / [Nominatim](https://nominatim.openstreetmap.org) | Harbour coordinates | 🔌 | Confirm lat/lon (1 request/sec, set a User-Agent) |

## 3. Species identity, biology and names
| Source | What it gives | Access | Status | Use |
|---|---|---|---|---|
| **WoRMS** (World Register of Marine Species), [REST API](https://www.marinespecies.org/rest/) | Accepted scientific name, AphiaID, synonyms, classification | `GET /AphiaRecordsByMatchNames?scientificnames[]=…`, free (the endpoint exists ✅; confirm the exact parameter in the REST docs on Day 3). WoRMS asks users not to harvest the whole database, so send only your ~300 names, in small batches | 🔌 | **Name normalisation**, the single source of truth for scientific names |
| **FishBase** through [rfishbase](https://docs.ropensci.org/rfishbase/) / parquet | Max length, depth range, habitat, **common names in many languages (Tamil included)**, morphology, importance to fisheries | Parquet tables on Source Cooperative S3 (2025-04 release). Python reads them with `duckdb`/`pandas`. R `rfishbase::fb_tbl()` is the fallback | 🔌 ⚠️ confirm the parquet URL paths on Day 3 | Species facts, candidate Tamil names |
| FishBase [Common Names table manual](https://fishbase.se/manual/FishBaseThe_COMMON_NAMES_Table.htm) | How its vernacular names are sourced and ranked | Read | ⬇️ | Know which Tamil names to trust |
| **Gurusamy (1994)**, *Scientific, common and vernacular names of commercially important fin and shell fishes. 4. Tamilnadu*, CMFRI ([Krishi record](https://krishi.icar.gov.in/ohs-2.3.1/index.php/record/view/64523)) | Authoritative **Tamil names** for TN commercial fishes | PDF | ⬇️ **Still needed** | Primary Tamil-name source |
| **ZSI Occasional Paper 216**, Mishra & Krishnan (2003), marine fishes of Pondicherry and Karaikal ([PDF](https://zsi.gov.in/PDFVolumes/occpapers/216/index.pdf)) | Species checklist for Pondicherry and Karaikal | PDF | ⬇️ **Still needed** | `checklist` rows for the Puducherry and Karaikal locations |
| ZSI Occasional Paper 56, Venkateswarlu, *Scientific, common and vernacular names of fishes of India* ([PDF](https://zsi.gov.in/PDFVolumes/occpapers/056/index.pdf)) | Vernacular names, India-wide | PDF | ⬇️ | Second Tamil-name source |
| Jeacoumar et al., checklist of 88 commercially important species from Puducherry coastal waters | 88 species, 36 families | Paper | ⬇️ ⚠️ locate the full text | `literature` rows for Puducherry |
| [India Biodiversity Portal](https://indiabiodiversity.org) | Species pages and observations from India | Web/API | 🔌 ⚠️ | Extra observations and images |

## 4. Occurrence records (dated and geo-referenced)
| Source | What it gives | Access | Status | Notes |
|---|---|---|---|---|
| **GBIF**, [API docs](https://techdocs.gbif.org/en/openapi/) | Specimen and observation records with `eventDate` and coordinates, CMFRI/IndOBIS datasets included | Async **download API** (free account) with predicates: polygon of the TN/PY coast, `taxonKey` for Actinopterygii + Elasmobranchii. **Don't hard-code keys:** resolve them at runtime with `GET https://api.gbif.org/v1/species/match?name=Actinopterygii&rank=CLASS`. Checked Dec 2026: key 204 = Actinopterygii but the record is flagged *deleted* (2022); 121 = Elasmobranchii, `hasCoordinate=true`, `hasGeospatialIssue=false`, `occurrenceStatus=PRESENT` | 🔌 | **Cite the download DOI** (GBIF requires it). Licences are CC0, CC-BY or CC-BY-NC per record |
| **OBIS**, [data access manual](https://manual.obis.org/access), API `https://api.obis.org/v3/` | Marine occurrence records, many Indian datasets (IndOBIS, CMLRE) | Python `pyobis` or the API with a WKT `geometry` polygon; full exports as CSV/Parquet | 🔌 ⚠️ the manual warns against the API for bulk pulls, so use pagination or the export | Deduplicate against GBIF (many datasets appear in both) |
| **iNaturalist**, [API v1](https://api.inaturalist.org/v1/docs/) | Citizen observations with photos | `/v1/observations?taxon_id=47178&place_id=…&quality_grade=research` (47178 = Actinopterygii, checked ✅; look up the place_id for TN/India on inaturalist.org/places) | 🔌 | Capped at 10k results per query, so split by month. **Also a source of CC-licensed photos** |
| Fishery Survey of India, [FSI database](https://fsi.gov.in/database) | Research survey data for the EEZ | Web | ⚠️ | Offshore context only |

## 5. Images, conservation and context
| Source | What it gives | Access | Status | Use |
|---|---|---|---|---|
| **Wikimedia Commons** API | CC-BY / CC-BY-SA / PD fish photos | `https://commons.wikimedia.org/w/api.php` | 🔌 | Primary image source; store author and licence |
| iNaturalist photos | CC-licensed photos with an attribution string | API `photos[].license_code` | 🔌 | Fallback images (skip any photo marked "all rights reserved") |
| **Your own photos** (Karaikal harbour) | Real local catch photos | Phone camera | 📷 Week 4 | Best images, field verification |
| **IUCN Red List** API v4, [api.iucnredlist.org](https://api.iucnredlist.org) | Threat category per species | Free token (account) | 🔌 ✉️ token | `conservation_status.iucn_category` |
| **Wildlife (Protection) Act 1972, Schedule I** (2022 amendment) | Legally protected marine fishes (whale shark, sawfishes, guitarfishes, seahorses, giant grouper and others) | Gazette / MoEFCC | ⬇️ ⚠️ verify the list | "Protected: do not catch" banner |
| **INCOIS PFZ advisories**, [PFZ page](https://incois.gov.in/MarineFisheries/PfzAdvisory) | Daily potential fishing zones, TN North and South sectors, available in Tamil | Web. API by request (osf@incois.gov.in) | ✉️ optional | Deep link only in v1 |
| **Open-Meteo Marine API**, `https://marine-api.open-meteo.com/v1/marine` | Wave height, swell, period (free, no key, CORS-enabled) | Browser fetch | 🔌 | Weather card (*not a safety tool*) |
| Sea Around Us, [AWS open data](https://registry.opendata.aws/sau-global-fisheries-catch-data/) | Reconstructed EEZ catch by taxon | S3 `fisheries-catch-data` | 🔌 optional | Long-term India EEZ context chart |
| Indiastat, Puducherry landings by species 2022-23 ([table](https://www.indiastat.com/table/template/puducherry-state/agriculture/selected-state-wise-marine-fish-landings-species-i/1455934)) | Species-wise PY landings | 💰 Paid (check whether NIT has institutional access) | Optional |
| data.gov.in / tn.data.gov.in | Mostly fish **export** datasets ([example](https://community.data.gov.in/?p=111150)), no landing-centre species data found | ⚠️ | Low priority |

## 6. Email templates (send on Day 1)
> Send from your institutional email, **cc Dr. Kumaran**. A request coming through the mentor or the NIT department gets answered faster.

### 6.1 CMFRI NMFDC (most important)
**To:** the NMFDC contact listed in the NMFDC data summary, or the Director, ICAR-CMFRI, Kochi. The Fishery Resources Assessment, Economics and Extension Division (FRAEED) handles landings data.
**Subject:** Data request for academic internship project: month-wise species landings, Tamil Nadu & Puducherry

```
Respected Sir/Madam,

I am [Name], an intern at NIT Puducherry, Karaikal, working under the guidance of
Dr. Kumaran on "Fish Connect", a non-commercial academic web application that
organises documented marine fish species information by coastal location and month
for Tamil Nadu and Puducherry.

We have referred to CMFRI's published annual landing estimates and MFIS No. 265
(Varghese et al., 2025). For the academic prototype, we request access to:
  1. Month-wise, species/resource-wise marine fish landings for Tamil Nadu and
     Puducherry (preferably 2019–2024), and if possible by landing centre or zone.
  2. Any list of species recorded at major landing centres (Chennai, Cuddalore,
     Puducherry, Karaikal, Nagapattinam, Mandapam, Thoothukudi, Colachel).

The data will be used only for this academic project, fully credited to ICAR-CMFRI
in the application and report, and not redistributed in raw form. We are happy to
follow any data-use agreement or fee procedure.

Thank you,
[Name], [Programme], NIT Puducherry, Karaikal
Mentor: Dr. Kumaran, [Department]
```

### 6.2 TN Fisheries Dept and Puducherry Fisheries Dept
Same structure. Ask for landing-centre-wise species lists, Tamil fish names used locally, and the current fishing-ban GO.

### 6.3 INCOIS (optional)
**To:** osf@incois.gov.in. Ask for API access (APPID) to the PFZ advisories for the TN North and South sectors, for academic display with attribution.

## 7. Licensing and attribution rules (put them on the app's "Sources" page)
- **GBIF:** cite the download DOI. Respect per-record CC-BY-NC, which is acceptable for a non-commercial academic app.
- **OBIS:** cite the dataset citations.
- **FishBase:** CC-BY-NC. Cite "Froese, R. and D. Pauly. Editors. FishBase. www.fishbase.org, version (04/2025)".
- **WoRMS:** cite "WoRMS Editorial Board (year)".
- **CMFRI PDFs:** cite each paper. Tables are re-keyed as facts with citation, not republished as PDFs.
- **Images:** show the author and licence under every photo. Never use an image without a licence field.
