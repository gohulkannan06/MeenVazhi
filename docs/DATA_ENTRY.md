# Adding literature, landing-centre and field records

The location pages are only as good as their evidence. OBIS/GBIF records cover most locations, but
Nagapattinam and Pulicat are thin (see `docs/QA_REPORT.md`). Papers, CMFRI landing-centre reports and
our own harbour visits fill those gaps.

## 1. Register the source
Add one line to `data/manual/sources.csv` for each paper, report or field visit, e.g. a code like
`ZSI_OP216` or `FIELD_KARAIKAL_2026_12`. `source_type` is one of publication, dataset, api, checklist,
field, expert, government.

## 2. Type the records
One row per species x location x month in `data/manual/literature_records.csv`:

| column | what to write |
|---|---|
| source_code | the code from step 1 |
| scientific_name | the name as printed; Tamil and English names we already know also work |
| location_slug | chennai-kasimedu, pulicat, cuddalore, puducherry, karaikal, nagapattinam, mandapam-rameswaram, thoothukudi, kanyakumari, colachel (see `locations.csv`) |
| month | 1-12; leave blank if the source only says the fish occurs there |
| year | if given |
| evidence_type | literature, landing_record, checklist or field_observation (blank: literature if a month is given, else checklist) |
| confidence | high (specimen/landing data), medium (survey list), low (secondary mention) |
| quantity_kg | only when the source gives a catch figure |
| page_ref | page, table or figure, so anyone can check the row (required) |
| notes | anything useful |

Only enter what the source actually says. Do not fill in months that are not printed.

## 3. Validate and load
```
python -m pipeline.literature     # lists problems with suggestions; writes nothing if any row is bad
python -m pipeline.load_db
python -m pipeline.qa             # check coverage went up
```
A species that is not in the catalogue yet goes into `species_seed.csv` first, then
`python -m pipeline.species_worms` resolves it.
