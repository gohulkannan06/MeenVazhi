# 09: Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation | Fallback |
|---|---|---|---|---|---|
| R1 | **CMFRI NMFDC does not reply or refuses within 4 weeks** | High | Medium | Send on Day 1 through the mentor; follow up on Day 8 | The evidence model works without it: literature, GBIF/OBIS and checklists. Mention the request in the report as future work |
| R2 | **Sparse month coverage** for some locations (GBIF/OBIS are thin in some places) | High | High | Prioritise literature mining per location. Use the field visit. Widen the radius to 40 km for sparse locations (and record that) | Show coverage honestly with the "known from this area" section. Report coverage % as a finding |
| R3 | **Tamil names conflict** between sources or districts | High | Medium | Store every variant with its source. Use the priority order (field > Gurusamy > ZSI > FishBase). Show the scientific name everywhere | Mark the name as "unverified" in the UI |
| R4 | **Image licensing**: not enough CC images | Medium | Medium | Wikimedia Commons + iNaturalist CC photos + your own harbour photos | Placeholder silhouette per body shape with "Photo needed". Never use an unlicensed image |
| R5 | **GBIF/OBIS coordinate errors** (land points, or deep-sea species at the harbour) | Medium | Medium | `hasGeospatialIssue=false`, coordinateUncertainty filter, depth sanity check (QA) | Exclude the flagged rows and keep a log |
| R6 | **FishBase parquet path or schema changes** | Medium | Low | Check on Day 3 with a small duckdb query | Install R + `rfishbase` and export CSVs, or key facts by hand for the top species |
| R7 | **Scope creep** (too many extras) | High | High | A-list features only until Day 18. Stretch only after checkpoint 3 | Cut B-features first, then A14–A16 |
| R8 | **Python/MySQL setup problems on Windows** | Medium | Medium | Use winget installs. Docker Desktop with a MySQL container is the alternative | SQLite for local development (SQLAlchemy makes it a config switch), MySQL only in production |
| R9 | **PWA quirks on iOS** (no install prompt, storage eviction) | Medium | Low | Show the "Add to Home Screen" tip. Call `navigator.storage.persist()` | Document as a known limitation; Android is the primary target |
| R10 | **Hosting limits** (PythonAnywhere free CPU, outbound allowlist, renewal) | Medium | Medium | Client-side external API calls, small images, pipeline runs locally | Render + Aiven MySQL |
| R11 | **Users read a record as a guarantee of catch** | Medium | High (trust) | Disclaimer on every list, "documented in" wording, no "probability" language | About page explains the method |
| R12 | **Protected-species list errors** | Low | High | Key it from the official gazette, cite it, have the mentor review it | Show only the IUCN category until verified |
| R13 | **Ban-period dates wrong or changed** | Low | Medium | Cite the GO. Show "As per GO No. …, verify locally" | Hide the banner if unverified |
| R14 | **Field visit not possible** (weather, permission) | Low | Medium | Plan 2 alternative mornings. Contact the Karaikal Fisheries Dept office | Phone or WhatsApp verification with fisher contacts using photo cards |
| R15 | **Credentials leaked to GitHub** | Low | High | `.env` in `.gitignore`, `.env.example` only. Review `git status` before each commit | Rotate the keys immediately |
