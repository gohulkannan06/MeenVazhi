# 06: PWA and Offline Access (Week 3)

## 1. What "offline" means in Fish Connect
| Works offline | Does not work offline |
|---|---|
| App shell (all pages' HTML, CSS, JS, icons, fonts) | New data or updates |
| Any location the user **downloaded** (all months, species list, profiles, thumbnails, sources) | Locations not downloaded (an "available offline" filter shows which are saved) |
| Pages visited recently, served from the runtime cache | Weather card, INCOIS link, sightings upload (queued, see §6) |
| Search, among downloaded species | Full server-side fuzzy search |

Every offline screen shows: **"Offline · data saved on 12 Jan 2027 (version 20270112.1)"**.

## 2. Web app manifest (`static/manifest.webmanifest`)
```json
{
  "name": "Fish Connect – மீன் இணைப்பு",
  "short_name": "Fish Connect",
  "start_url": "/?source=pwa",
  "scope": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#0b5d7a",
  "lang": "ta-IN",
  "icons": [
    {"src": "/static/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
    {"src": "/static/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
    {"src": "/static/icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
  ],
  "screenshots": [
    {"src": "/static/icons/screen-mobile.png", "sizes": "1080x1920", "type": "image/png", "form_factor": "narrow"}
  ]
}
```
The Tamil subtitle "மீன் இணைப்பு" (literally "fish connect") is a suggestion. Confirm it with your mentor.

## 3. Service worker (`/sw.js`, served from root so its scope is `/`)
| Request type | Strategy | Cache name |
|---|---|---|
| App shell: `/`, `/offline`, CSS, JS, icons, Bootstrap, Leaflet, Chart.js (self-host them; do not rely on a CDN) | **Precache** on install | `fc-shell-v{N}` |
| HTML pages (`/location/*`, `/species/*`) | **Network-first**, falling back to cache, then to `/offline` | `fc-pages` |
| `/api/*` GET | **Network-first** with a 4 s timeout, falling back to cache | `fc-api` |
| Species images `/static/img/species/*` | **Cache-first** (immutable files) | `fc-img` (LRU, max 400 entries) |
| Map tiles (OSM) | **Stale-while-revalidate**, max 200 tiles | `fc-tiles` (respect the OSM tile policy; light use only) |
| Open-Meteo, INCOIS | **Network-only** | – |

Lifecycle:
- On `activate`, delete caches whose version ≠ current.
- Show a **"New version available, tap to refresh"** toast through `postMessage` when a new SW is waiting.

Skeleton:
```js
const V = 'v1';
const SHELL = ['/', '/offline', '/static/css/app.css', '/static/js/app.js', /* ... */];
self.addEventListener('install', e => e.waitUntil(caches.open(`fc-shell-${V}`).then(c => c.addAll(SHELL))));
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('fc-shell-') && k !== `fc-shell-${V}`).map(k => caches.delete(k))))
));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  if (url.pathname.startsWith('/static/img/species/')) return e.respondWith(cacheFirst(e.request, 'fc-img'));
  if (url.pathname.startsWith('/api/'))               return e.respondWith(networkFirst(e.request, 'fc-api', 4000));
  if (e.request.mode === 'navigate')                  return e.respondWith(networkFirst(e.request, 'fc-pages', 4000, '/offline'));
});
```

## 4. IndexedDB design (`fish-connect` database, via the `idb` library)
| Object store | Key | Value |
|---|---|---|
| `packs` | `slug` | `{slug, name_en, name_ta, data_version, saved_at, species_ids[], months:{1:[ids],…}, checklist_only:[ids]}` |
| `species` | `id` | Full profile JSON (names, facts, conservation, sources, image paths) |
| `sources` | `id` | Citation JSON |
| `meta` | `key` | `{last_sync, data_version}` |
| `outbox` | auto | Queued sightings (stretch B1) |

**Download flow** ("Save Karaikal for offline" button):
1. `GET /api/offline-pack/karaikal`, then write `packs`, `species` and `sources` in one transaction.
2. Pre-fetch every thumb and medium image URL into `fc-img` (with a progress bar, e.g. "84 / 120 images").
3. Show "Saved ✓ 2.1 MB · 12 Jan 2027".
4. Ask `navigator.storage.persist()` so the browser does not evict the data.

**Reading offline:** the page JS tries the API first. If `navigator.onLine === false` or the fetch fails, it renders from IndexedDB with the same templates (client-side render functions in `offline.js`).

**Update on reconnect:**
- On `online` or app start, compare `GET /api/meta.data_version` with the stored version.
- If newer, show "Updates available for 2 saved locations, Update now?" and re-download those packs.

## 5. Install experience
- Capture `beforeinstallprompt` and show an **"Install app"** button in the navbar.
- iOS Safari has no prompt. Show a one-time tip: "Share → Add to Home Screen".

## 6. Offline sightings queue (stretch)
Submitting while offline:
1. The form saves the sighting (photo as a Blob) to `outbox`.
2. On `online`, or through Background Sync where supported, it POSTs and then deletes the entry.

## 7. Testing offline (do this on a real Android phone)
1. Deploy to HTTPS. Open in Chrome, then **Install**.
2. Download the Karaikal and Puducherry packs.
3. Turn on **airplane mode**. Open the app from the home screen.
4. Check: home loads, Karaikal months switch, species pages open with images, the Tamil toggle works, and the "Offline · saved on …" banner shows.
5. Open a *non-downloaded* location: the page explains it is not saved.
6. Back online: bump `data_version` on the server, reopen, and check that the update prompt appears.
7. Chrome DevTools → Application: inspect Cache Storage, IndexedDB and SW status. Run the Lighthouse PWA audit.
