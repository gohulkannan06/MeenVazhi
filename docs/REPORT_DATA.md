# MeenVazhi: figures for the internship report

Generated 2026-12-04 from data version `20261204.1` by `python -m pipeline.report_data`.
Quote these numbers, not older ones. Re-run after every data load.

## Headline numbers (abstract)

| Measure | Value |
|---|---:|
| Locations covered | 10 |
| Species in the catalogue | 981 |
| Species with at least one location record | 541 |
| Evidence rows (species × location × month × source) | 1739 |
| Underlying records summarised in those rows | 2010 |
| Recorded species with a Tamil-script name | 182 (34%) |
| Recorded species with a licensed photo | 388 (72%) |
| Sources cited | 14 |

## Evidence mix

| Evidence type | Rows | Share |
|---|---:|---:|
| Landing-centre record (literature) | 0 | 0.0% |
| Published literature | 0 | 0.0% |
| Dated occurrence record (GBIF/OBIS) | 1739 | 100.0% |
| Regional checklist (no month) | 0 | 0.0% |
| Field observation / moderated sighting | 0 | 0.0% |

## Species per location

Top species are ranked by the number of underlying records.

| Location | State | Species | of which non-marine | Dated months | Most-recorded species |
|---|---|---:|---:|---:|---|
| Pulicat (Pazhaverkadu) | Tamil Nadu | 47 | 4 | 7/12 | *Terapon jarbua* (Jarbua terapon); *Rachycentron canadum* (Cobia); *Nuchequula gerreoides* (Decorated ponyfish); *Lutjanus erythropterus* (Crimson snapper); *Selaroides leptolepis* (Yellowstripe scad) |
| Chennai (Kasimedu Fishing Harbour) | Tamil Nadu | 259 | 21 | 12/12 | *Diodon hystrix* (Spot-fin porcupinefish); *Terapon jarbua* (Jarbua terapon); *Psettodes erumei* (Indian spiny turbot); *Oreochromis niloticus* (Nile tilapia); *Hippocampus kuda* (Spotted seahorse) |
| Puducherry Fishing Harbour (Thengaithittu) | Puducherry | 113 | 6 | 12/12 | *Oreochromis mossambicus* (Mozambique tilapia); *Etroplus suratensis* (Pearlspot); *Diodon holocanthus* (Longspined porcupinefish); *Gerres filamentosus* (Whipfin silverbiddy); *Odonus niger* (Red-toothed triggerfish) |
| Cuddalore Fishing Harbour | Tamil Nadu | 130 | 3 | 11/12 | *Psettodes erumei* (Indian spiny turbot); *Pomadasys argyreus* (Bluecheek silver grunt); *Narke dipterygia* (Numbray); *Pomadasys maculatus* (Saddle grunt); *Caranx ignobilis* (Giant trevally) |
| Karaikal Fishing Harbour | Puducherry | 53 | 6 | 10/12 | *Channa striata* (Striped snakehead); *Oreochromis mossambicus* (Mozambique tilapia); *Lutjanus rivulatus* (Blubberlip snapper); *Pampus argenteus* (Silver pomfret); *Parastromateus niger* (Black pomfret) |
| Nagapattinam Fishing Harbour | Tamil Nadu | 2 | 0 | 1/12 | *Rastrelliger kanagurta* (Indian mackerel); *Sillago sihama* (Silver sillago) |
| Mandapam / Rameswaram | Tamil Nadu | 221 | 1 | 12/12 | *Gobiopsis quinquecincta* (Fiveband barbelgoby); *Nematalosa nasus* (Bloch's gizzard shad); *Hemiramphus far* (Blackbarred halfbeak); *Chaetodon collare* (Redtail butterflyfish); *Gymnothorax favagineus* (Laced moray) |
| Thoothukudi Fishing Harbour | Tamil Nadu | 77 | 2 | 10/12 | *Scomberomorus commerson* (Narrow-barred Spanish mackerel); *Megalaspis cordyla* (Torpedo scad); *Pomadasys argyreus* (Bluecheek silver grunt); *Plicofollis argyropleuron* (Longsnouted catfish); *Parupeneus cyclostomus* (Goldsaddle goatfish) |
| Colachel Fishing Harbour | Tamil Nadu | 70 | 6 | 10/12 | *Caranx heberi* (Blacktip trevally); *Odonus niger* (Red-toothed triggerfish); *Pterois miles* (Devil firefish); *Pterois russelii* (Plaintail turkeyfish); *Acroteriobatus variegatus* (Stripenose guitarfish) |
| Kanyakumari | Tamil Nadu | 28 | 3 | 11/12 | *Diodon holocanthus* (Longspined porcupinefish); *Caranx heberi* (Blacktip trevally); *Megalaspis cordyla* (Torpedo scad); *Ablennes hians* (Flat needlefish); *Alopias pelagicus* (Pelagic thresher) |

## Records by month (all locations)

Uneven months mostly reflect when surveys and uploads happened, not fish abundance. Say so in the report.

| Month | Evidence rows | Distinct species |
|---|---:|---:|
| Jan | 431 | 261 |
| Feb | 69 | 62 |
| Mar | 53 | 46 |
| Apr | 73 | 58 |
| May | 78 | 63 |
| Jun | 65 | 53 |
| Jul | 108 | 88 |
| Aug | 74 | 54 |
| Sep | 405 | 174 |
| Oct | 201 | 107 |
| Nov | 65 | 60 |
| Dec | 117 | 90 |

## References

Sources that at least one loaded row points to, generated from `data/manual/sources.csv`. Check each against the original before submitting.

1. Govt. of Tamil Nadu / Ministry of Fisheries. (2026). *Annual fishing ban period for mechanised boats (Tamil Nadu east and west coasts) - verify against current G.O*. https://fisheries.tn.gov.in Accessed 2026-12-03.
2. Froese, R. and D. Pauly (eds.). (2025). *FishBase (species facts and common names; release 04/2025)*. FishBase.org. https://www.fishbase.se Accessed 2026-12-03. Licence: CC-BY-NC 3.0.
3. GBIF.org. (2026). *GBIF occurrence search API records*. https://www.gbif.org Accessed 2026-12-03. Licence: Per-record (CC0 / CC-BY / CC-BY-NC).
4. iNaturalist. (2026). *iNaturalist taxon photos (Creative Commons licensed; photographer credited per image)*. https://www.inaturalist.org Accessed 2026-12-03. Licence: Per-photo CC licence.
5. ICAR-CMFRI. (2016). *Marine fish landings in Puducherry for the year 2015 (in tonnes)*. https://cmfri.org.in/po2015 Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
6. ICAR-CMFRI. (2014). *Marine fish landings in Tamil Nadu for the year 2013 (in tonnes)*. https://cmfri.org.in/TN Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
7. ICAR-CMFRI. (2017). *Marine fish landings in Tamil Nadu for the year 2016 (in tonnes)*. https://cmfri.org.in/tamilnadu2016 Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
8. ICAR-CMFRI. (2018). *Marine fish landings in Tamil Nadu for the year 2017 (in tonnes)*. https://cmfri.org.in/tamilnadu2017 Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
9. ICAR-CMFRI. (2019). *Marine fish landings in Tamil Nadu for the year 2018 (in tonnes)*. https://cmfri.org.in/tamilnadu2018 Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
10. MeenVazhi team. (2026). *MeenVazhi team seed list of commercially important species with commonly used Tamil names (NOT yet field-verified)*. Accessed 2026-12-03.
11. OBIS / IOC-UNESCO. (2026). *Ocean Biodiversity Information System (OBIS) occurrence records*. https://obis.org Accessed 2026-12-03. Licence: Per-dataset (CC0 / CC-BY / CC-BY-NC).
12. Varghese, E.; Jayasankar, J.; Vinod, K.; et al. (2025). *Temporal trends and recent patterns in marine fish landings of Tamil Nadu and Puducherry (MFIS Technical & Extension Series No. 265)*. ICAR-CMFRI. https://eprints.cmfri.org.in/19888/ Accessed 2026-12-03. Licence: Cite ICAR-CMFRI.
13. Govt. of India (MoEFCC). (2022). *Wildlife (Protection) Act, 1972, Schedule I (as amended 2022) - verify species list against gazette*. https://moef.gov.in Accessed 2026-12-03.
14. WoRMS Editorial Board. (2026). *World Register of Marine Species (taxonomy and accepted names)*. VLIZ. https://www.marinespecies.org Accessed 2026-12-03. Licence: CC-BY 4.0.

Listed in sources.csv but not yet cited by any row: COMMUNITY_SIGHTINGS, IUCN_REDLIST.
