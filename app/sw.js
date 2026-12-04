/* MeenVazhi service worker. Served at /sw.js so its scope is the whole site. */
const VERSION = "{{ version }}";
const SHELL = `mv-shell-${VERSION}`;
const PAGES = "mv-pages";      // HTML pages (runtime + offline packs)
const IMAGES = "mv-images";    // species photos (cache-first, immutable)
const API = "mv-api";          // JSON API responses
const TILES = "mv-tiles";      // OpenStreetMap tiles (small, best-effort)
const MAX_TILES = 300;

const SHELL_FILES = {{ shell_files | tojson }};

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(SHELL_FILES)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("mv-shell-") && k !== SHELL).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data === "skipWaiting") self.skipWaiting();
});

function timeout(ms) {
  return new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), ms));
}

async function networkFirst(request, cacheName, ms, fallbackUrl) {
  const cache = await caches.open(cacheName);
  try {
    const response = await Promise.race([fetch(request), timeout(ms)]);
    if (response && response.ok) cache.put(request, response.clone());
    return response;
  } catch (err) {
    const cached = (await cache.match(request)) || (await caches.match(request, { ignoreVary: true }));
    if (cached) return cached;
    if (fallbackUrl) return caches.match(fallbackUrl);
    throw err;
  }
}

async function cacheFirst(request, cacheName) {
  const cached = await caches.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) (await caches.open(cacheName)).put(request, response.clone());
  return response;
}

async function trimCache(cacheName, max) {
  const cache = await caches.open(cacheName);
  const keys = await cache.keys();
  for (let i = 0; i < keys.length - max; i++) await cache.delete(keys[i]);
}

async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request);
  const network = fetch(request).then((res) => {
    if (res.ok) cache.put(request, res.clone()).then(() => trimCache(cacheName, MAX_TILES));
    return res;
  }).catch(() => cached);
  return cached || network;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  if (url.hostname.endsWith("tile.openstreetmap.org")) {
    event.respondWith(staleWhileRevalidate(req, TILES));
    return;
  }
  if (url.origin !== self.location.origin) return;   // Open-Meteo, INCOIS: network only

  if (url.pathname.startsWith("/static/img/species/")) {
    event.respondWith(cacheFirst(req, IMAGES));
  } else if (url.pathname.startsWith("/static/")) {
    event.respondWith(cacheFirst(req, SHELL));
  } else if (url.pathname === "/api/csrf") {
    return;                                            // token must always come from the server
  } else if (url.pathname.startsWith("/api/")) {
    event.respondWith(networkFirst(req, API, 4000));
  } else if (req.mode === "navigate") {
    // The sighting form works offline (the outbox sends it later), also when opened as /sighting?species_id=…
    event.respondWith(networkFirst(req, PAGES, 4000, url.pathname === "/sighting" ? "/sighting" : "/offline"));
  }
});
