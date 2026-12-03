# 10: Report, Demo and Comparison with Existing Systems

## 1. Internship report outline
1. **Title page.** Fish Connect: A Location-Based Marine Fish Species Information System for Tamil Nadu and Puducherry. Name, mentor, NIT Puducherry, Karaikal, dates.
2. **Abstract** (≤ 250 words). Include the key numbers: locations, species, records, % Tamil names verified, offline support.
3. **Introduction.**
   - The TN and PY fisheries context, from MFIS 265: TN landings peaked at 7.75 lakh t in 2019 and were 6.79 lakh t in 2024; PY peaked at 0.79 lakh t in 2015 and was 0.53 lakh t in 2024. TN has about 570 fishing villages and about 350 landing centres.
   - The problem statement.
4. **Objectives:** from the proposal, plus the beyond-paper objectives.
5. **Existing systems and gap analysis:** §3 below.
6. **Data sources and the evidence model:** doc 02 and doc 01 §4. The key contribution.
7. **System design:** architecture, ER diagram, API (doc 03).
8. **Data pipeline:** cleaning, WoRMS normalisation, spatial assignment, QA results (doc 04).
9. **Implementation:** UI screenshots in Tamil and English, PWA/offline design (doc 06), extra features (doc 05).
10. **Testing and evaluation:** test results, Lighthouse scores, the offline test, the field validation results (names verified, agreement rate).
11. **Results:**
    - coverage tables (location × month heatmap of documented records)
    - species counts per location
    - evidence-type mix
12. **Limitations:** records ≠ availability, uneven coverage, state-level landings only, Tamil-name variability.
13. **Future scope:** doc 05 §C.
14. **Conclusion.**
15. **References:** auto-generated from the `sources` table (export it to a reference list).
16. **Appendices:** schema DDL, API list, QA report, field-visit sheet.

## 2. Demo script (8–10 minutes)
| Time | Show | Say |
|---|---|---|
| 0:00 | Home page on a phone, Tamil UI | "Fish Connect, in Tamil first, for fishers of TN and Puducherry." |
| 0:45 | Tap Karaikal on the map, month = current month | "Species documented here this month, and *how we know*." Point at the evidence badges |
| 2:00 | Open the Indian mackerel or seer fish profile. Tap 🔊 | Tamil name spoken, photo credit, sourced facts, seasonality heatmap |
| 3:30 | Switch to April or May | Ban-season banner. "This explains the dip CMFRI reports in Q2." |
| 4:15 | Search "vanjram" (typo) | Fuzzy search finds Vanjiram / *Scomberomorus commerson* |
| 5:00 | Open a protected species | Schedule I warning |
| 5:45 | Identify-by-features: 3 taps | Narrows to a handful of candidates |
| 6:30 | "Download Karaikal for offline", then **airplane mode** | The app still works, showing "saved on …". This is the key PWA moment |
| 7:30 | Admin: coverage dashboard, CSV import | "Designed to grow beyond the internship." |
| 8:30 | Sources page and CMFRI charts | Credibility. "Every record is traceable." |
| 9:15 | Close: numbers + future scope | ML image ID from our harbour photos, NMFDC monthly data |

**Backups:** a screen-recorded video of the whole demo, and a local copy running on a laptop (`flask run`) in case the network fails.

## 3. Comparison with existing systems
Check each claim against the official source before submitting. These are summaries from public articles.

| Feature | **Fish Connect** | **Thoondil** (TN Fisheries Dept + NCCR) | **Fisher Friend Mobile App** (MSSRF) | **MACHLI** |
|---|---|---|---|---|
| Main purpose | Species information by location and month | Fisher tracking and safety, two-way messaging with the department | Sea-safety and fishing info: wind, waves, GPS, PFZ | ⚠️ **Could not verify.** Confirm the exact name and official source, or drop it from the comparison |
| Species profiles (Tamil, English, scientific names) | ✅ | ❌ (not its focus) | ❌ / limited | ? |
| Location × month species records with sources | ✅ | ❌ | ❌ | ? |
| Weather and waves | Context card only (Open-Meteo, not for safety) | Department alerts | ✅ core feature | ? |
| PFZ advisories | Link to INCOIS | ? | ✅ | ? |
| Offline | ✅ PWA offline packs | App | Partial | ? |
| Languages | Tamil, English | Tamil, English | Tamil, English, Telugu, Malayalam | ? |
| Protected species and ban season | ✅ | ? | ? | ? |
| Platform | Web / PWA (any phone, no Play Store needed) | Android | Android | ? |

**Sources for this table:**
- [TN Fisheries: Thoondil](https://fisheries.tn.gov.in/Thoondil)
- [DTNext: Fisher Friend app set for Kerala rollout](https://www.dtnext.in/news/chennai/mssrfs-fisher-friend-mobile-app-all-set-for-kerala-rollout)
- [Qualcomm Wireless Reach: Fisher Friend](https://www.qualcomm.com/company/corporate-responsibility/empowering-digital-transformation/wireless-reach/projects/fisher-friend)
- [The News Minute: TN fishermen and smartphone tech](https://www.thenewsminute.com/tamil-nadu/how-tamil-nadus-fishermen-are-leveraging-smartphone-tech-boost-fish-yields-53072)

**Positioning statement for the report:** *Fish Connect complements, rather than replaces, safety and advisory apps such as Thoondil and Fisher Friend. Its contribution is an evidence-graded, source-linked, bilingual and offline-capable record of which species have been documented where and when along the Tamil Nadu and Puducherry coast.*
