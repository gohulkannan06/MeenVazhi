# MeenVazhi demo script (about 9 minutes)

The demo is for the mentor review and the final presentation. Each step uses data that is actually loaded. Check the
species named here against `docs/REPORT_DATA.md` after the last data load, since rankings can change.

## Before you start (the day before)
- [ ] The deployed site opens over HTTPS on the demo phone. Install it to the home screen.
- [ ] Save **Thoothukudi** and **Karaikal** for offline use. Check that the "saved on" date shows on the location page.
- [ ] Run `python -m ml.publish` on the demo machine so Photo ID is switched on; keep two fish photos in the phone gallery.
- [ ] Have one admin login ready. Submit a test sighting from the phone and leave it **pending**, so the
      moderation step has something to show.
- [ ] Screen-record the whole run once, to use as the backup video.
- [ ] Run a laptop copy (`flask --app wsgi run`) in case the venue network fails.
- [ ] Mirror the phone screen (scrcpy or similar), or use Chrome DevTools device mode on the laptop.

## Run
| Time | Do | Say |
|---|---|---|
| 0:00 | Home screen icon, then the app opens in Tamil | "MeenVazhi (மீன்வழி) shows which fish have been documented where along the Tamil Nadu and Puducherry coast, and in which month. It opens in Tamil." |
| 0:40 | **Map**, tap **Thoothukudi**, then choose the current month | "These are the species documented here in this month. Each one shows *how we know it*." Point at the evidence badge and the source. |
| 1:40 | Open **Vanjiram** (*Scomberomorus commerson*), the most-recorded species at Thoothukudi. Tap 🔊 | The Tamil name is spoken. Then show the photo credit and licence, the facts with their source, and the month-by-location chart. |
| 3:00 | Switch the language to English and back | "The whole interface is in both languages. Species names come from cited checklists." |
| 3:30 | Search **vanjram** (a misspelling) | "Spelling mistakes are tolerated. The search matches Tamil, transliterated, English and scientific names." |
| 4:10 | Open **Chennai** and find the **spotted seahorse** (*Hippocampus kuda*) | The **Schedule I, do not catch** warning. "Seahorses really are recorded here, and the app tells fishers that they are protected." |
| 4:50 | Select April or May on a location page | The fishing-ban banner. "This links to the drop in landings in April to June that CMFRI reports." |
| 5:20 | **Identify**: tap shape, then size, then water | "Three taps take you from hundreds of species to a short list. Only traits that FishBase documents are used, not guesses about colour." |
| 5:45 | **Photo ID**: choose a clear fish photo from the gallery (rehearse with the same file) | "The app names one species only when it is confident; otherwise it shows candidates. On photos from people it never trained on, the first answer is right about 85% of the time." Quote the numbers from `docs/MODEL_CARD.md`, and say harbour photos have not been measured. Needs a connection. |
| 6:10 | Turn on **airplane mode**. Open Thoothukudi, a month and a species | "The saved location still works, and it says when the data was saved. This matters at sea and at harbours with weak signal." |
| 7:00 | Still offline: **Report a sighting**, then submit | "With no signal, the sighting is kept on the phone." Turn airplane mode off: a toast says it was sent for review. |
| 7:40 | **Admin**: open the pending sighting and approve it with the species chosen | "A person checks it first. Once approved, it becomes a low-confidence field observation, and installed apps are told the data changed." |
| 8:20 | **Sources** page | "Every row traces back to a source: CMFRI, GBIF/OBIS, FishBase, checklists and our own field visits." |
| 8:45 | Close with the headline numbers from `REPORT_DATA.md`, then future work | Future work: monthly NMFDC data from CMFRI, more field records for Nagapattinam, and photo-based identification trained on moderated sightings. |

## Questions to expect
- **"Does a record mean I will catch it there this month?"** No. A record means the species was documented there in that month at least once. The evidence type and confidence show how strong that is.
- **"Why are some months busy and others empty?"** The pattern reflects when surveys and uploads happened, not how many fish there were. That is why the app shows evidence and does not predict catches.
- **"Why is Nagapattinam thin?"** There are few open records near it. The data-entry workflow (`docs/DATA_ENTRY.md`) and field visits are how it fills up.
- **"Are the Tamil names correct?"** Names carry their source, and ones checked in the field are marked. A native-speaker review is part of the plan.
- **"Why freshwater species such as tilapia at a harbour?"** Records come from points within each location's radius, which can include estuaries and backwaters. Point this out as a limitation. Do not hide it.
