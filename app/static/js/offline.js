/* PWA glue: service-worker registration, install button, offline banner and per-location offline packs.
   Pack metadata lives in IndexedDB ("meenvazhi" db, "packs" store); pages + photos live in Cache Storage. */
(function () {
  const S = window.MV_I18N || {};
  const DB_NAME = "meenvazhi", STORE = "packs";

  // ---------- tiny IndexedDB helper ----------
  function idb() {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open(DB_NAME, 1);
      open.onupgradeneeded = () => open.result.createObjectStore(STORE, { keyPath: "slug" });
      open.onsuccess = () => resolve(open.result);
      open.onerror = () => reject(open.error);
    });
  }
  async function packGet(slug) {
    const db = await idb();
    return new Promise((res) => { const r = db.transaction(STORE).objectStore(STORE).get(slug); r.onsuccess = () => res(r.result); r.onerror = () => res(undefined); });
  }
  async function packAll() {
    const db = await idb();
    return new Promise((res) => { const r = db.transaction(STORE).objectStore(STORE).getAll(); r.onsuccess = () => res(r.result || []); r.onerror = () => res([]); });
  }
  async function packPut(pack) {
    const db = await idb();
    return new Promise((res, rej) => { const tx = db.transaction(STORE, "readwrite"); tx.objectStore(STORE).put(pack); tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
  }
  window.MV = window.MV || {};
  MV.packs = { get: packGet, all: packAll };

  // ---------- service worker ----------
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").then((reg) => {
      reg.addEventListener("updatefound", () => {
        const w = reg.installing;
        w && w.addEventListener("statechange", () => {
          if (w.state === "installed" && navigator.serviceWorker.controller) showToast(S.update_ready, () => w.postMessage("skipWaiting"));
        });
      });
    });
    let refreshing = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => { if (!refreshing) { refreshing = true; location.reload(); } });
  }

  function showToast(text, onClick) {
    const t = document.createElement("button");
    t.className = "btn btn-dark position-fixed bottom-0 start-50 translate-middle-x mb-3 shadow";
    t.style.zIndex = 2000;
    t.textContent = text || "Update available – tap to refresh";
    t.onclick = () => { onClick && onClick(); t.remove(); };
    document.body.appendChild(t);
  }

  // ---------- install button ----------
  let deferredPrompt = null;
  const installBtn = document.getElementById("install-btn");
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault(); deferredPrompt = e;
    if (installBtn) installBtn.classList.remove("d-none");
  });
  installBtn && installBtn.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt(); await deferredPrompt.userChoice; deferredPrompt = null; installBtn.classList.add("d-none");
  });

  // ---------- offline banner ----------
  const banner = document.getElementById("offline-banner");
  function updateOnline() {
    if (!banner) return;
    banner.classList.toggle("d-none", navigator.onLine);
  }
  window.addEventListener("online", () => { updateOnline(); checkUpdates(); });
  window.addEventListener("offline", updateOnline);
  updateOnline();

  // ---------- offline packs ----------
  async function downloadPack(slug, btn, status) {
    btn.disabled = true;
    const res = await fetch(`/api/offline-pack/${slug}`);
    if (!res.ok) throw new Error("pack " + res.status);
    const pack = await res.json();
    const pages = await caches.open("mv-pages");
    const images = await caches.open("mv-images");
    const jobs = [
      ...pack.page_urls.map((u) => [pages, u]),
      ...pack.image_urls.map((u) => [images, u]),
    ];
    let done = 0;
    const step = async ([cache, url]) => {
      try { const r = await fetch(url, { credentials: "same-origin" }); if (r.ok) await cache.put(url, r); } catch (e) {}
      done++; status.textContent = `${done} / ${jobs.length}`;
    };
    for (let i = 0; i < jobs.length; i += 6) await Promise.all(jobs.slice(i, i + 6).map(step));
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
    await packPut({ slug, name: pack.location.name_en, name_ta: pack.location.name_ta, data_version: pack.data_version,
                    saved_at: new Date().toISOString(), lang: pack.lang, n_species: pack.species_ids.length,
                    n_files: jobs.length });
    btn.disabled = false;
    renderPackStatus(slug);
  }

  function fmtDate(iso) {
    try { return new Date(iso).toLocaleDateString(document.documentElement.lang === "ta" ? "ta-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" }); }
    catch (e) { return iso; }
  }

  async function renderPackStatus(slug) {
    const box = document.querySelector(`[data-pack="${slug}"]`);
    if (!box) return;
    const status = box.querySelector(".pack-status");
    const pack = await packGet(slug);
    status.textContent = pack ? `✓ ${S.saved_on || "Saved on"} ${fmtDate(pack.saved_at)} · ${pack.n_species} ${S.species || "species"}` : (S.not_saved || "");
    const btn = box.querySelector("button");
    btn.textContent = pack ? (S.update_offline || "Update offline copy") : (S.save_offline || "Save for offline");
  }

  document.querySelectorAll("[data-pack]").forEach((box) => {
    const slug = box.dataset.pack;
    const btn = box.querySelector("button");
    const status = box.querySelector(".pack-status");
    btn.addEventListener("click", () => downloadPack(slug, btn, status).catch(() => { btn.disabled = false; status.textContent = S.save_failed || "Could not save – are you online?"; }));
    renderPackStatus(slug);
  });

  // Offline: tell the user when the data they are looking at was saved.
  async function showSavedStamp() {
    const el = document.getElementById("saved-stamp");
    if (!el || navigator.onLine) return;
    const pack = await packGet(el.dataset.slug);
    if (pack) { el.textContent = `${S.offline_data || "Offline data saved on"} ${fmtDate(pack.saved_at)} (${pack.data_version})`; el.classList.remove("d-none"); }
  }
  showSavedStamp();

  // Back online: if the server has newer data than a saved pack, offer to refresh it.
  async function checkUpdates() {
    if (!navigator.onLine) return;
    const packs = await packAll();
    if (!packs.length) return;
    try {
      const meta = await (await fetch("/api/meta", { cache: "no-store" })).json();
      const stale = packs.filter((p) => p.data_version !== meta.data_version);
      if (stale.length) showToast(`${S.updates_available || "New data available for saved locations"} (${stale.length})`, async () => {
        for (const p of stale) {
          const box = document.querySelector(`[data-pack="${p.slug}"]`);
          if (box) box.querySelector("button").click();
          else location.href = `/location/${p.slug}`;
        }
      });
    } catch (e) {}
  }
  checkUpdates();
})();
