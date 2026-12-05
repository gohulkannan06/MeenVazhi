/* On-phone versions of the features the website runs on its server, plus the live camera and the
   catch log. Included only in the Android app. */
(function () {
  const path = location.pathname, S = window.APK_I18N || {};
  const $ = (q) => document.querySelector(q);
  const esc = (s) => (s == null ? "" : String(s)).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let speciesCache = null;
  const json = async (u) => (await fetch(u)).json();
  const allSpecies = async () => speciesCache || (speciesCache = await json("/search.json"));
  const fmt = (t, key, v) => (t || "").replace("{" + key + "}", v);
  const el = (html) => { const d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstElementChild; };
  const sName = (s) => (document.documentElement.lang === "ta" ? s.ta || s.en : s.en || s.ta) || s.s;

  function card(s, extra) {
    return `<div class="col"><a class="species-card" href="/species/${s.id}">
      <div class="species-thumb">${s.t ? `<img src="${s.t}" alt="">` : '<span class="msi">photo_camera</span>'}</div>
      <div class="body">${s.ta ? `<div class="ta">${esc(s.ta)}</div>` : ""}<div class="small">${esc(s.en)}</div><div class="sci">${esc(s.s)}</div>
      ${s.p ? `<span class="ev-badge badge-protected"><span class="msi">gavel</span>${esc(S.protected_short)}</span>` : ""}</div></a>${extra || ""}</div>`;
  }

  // ---------- storage: catches stay on the phone (IndexedDB holds photos comfortably) ----------
  function db() {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open("mv-local", 1);
      open.onupgradeneeded = () => {
        open.result.createObjectStore("catches", { keyPath: "id", autoIncrement: true });
        open.result.createObjectStore("draft");
      };
      open.onsuccess = () => resolve(open.result);
      open.onerror = () => reject(open.error);
    });
  }
  async function tx(store, mode, fn) {
    const d = await db();
    return new Promise((resolve, reject) => {
      const t = d.transaction(store, mode), req = fn(t.objectStore(store));
      t.oncomplete = () => resolve(req && req.result);
      t.onerror = () => reject(t.error);
    });
  }
  const catches = {
    all: async () => ((await tx("catches", "readonly", (s) => s.getAll())) || []).sort((a, b) => (b.date + b.id).localeCompare(a.date + a.id)),
    add: (r) => tx("catches", "readwrite", (s) => s.add(r)),
    remove: (id) => tx("catches", "readwrite", (s) => s.delete(id)),
  };

  // ---------- pictures ----------
  function canvasFrom(source, w, h, side, quality) {
    const k = Math.min(1, side / Math.max(w, h)), c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
    const g = c.getContext("2d");
    g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
    g.drawImage(source, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", quality);
  }
  function shrink(src, side, quality) {
    return new Promise((resolve, reject) => {
      const img = new Image(), url = typeof src === "string" ? src : URL.createObjectURL(src);
      img.onload = () => { resolve(canvasFrom(img, img.naturalWidth, img.naturalHeight, side, quality)); if (typeof src !== "string") URL.revokeObjectURL(url); };
      img.onerror = () => reject(new Error("image"));
      img.src = url;
    });
  }

  // ---------- the model on the phone ----------
  const waiting = new Map();
  let seq = 0;
  window.mvPhotoResult = (r, tag) => { const done = waiting.get(tag); waiting.delete(tag); if (done) done(r); };
  function recognise(dataUrl, fast) {
    return new Promise((resolve) => {
      const tag = "r" + ++seq;
      waiting.set(tag, resolve);
      MeenVazhiApp.identify(dataUrl, !!fast, tag);
    });
  }
  async function named(r) {
    const byAphia = new Map((await allSpecies()).map((s) => [s.a, s]));
    return r.top.map((c) => ({ s: byAphia.get(c.aphia), p: Math.round(c.p * 100), raw: c.p })).filter((c) => c.s);
  }

  function photoId() {
    const form = $("#photoid-form"); if (!form) return;
    const input = $("#photo"), preview = $("#photoid-preview"), btn = $("#photoid-go"), label = btn.innerHTML;
    const live = el(`<button type="button" class="btn btn-primary btn-lg w-100 mb-3" id="live-open"><span class="msi">photo_camera</span>${esc(S.live_camera)}</button>`);
    form.before(live);
    const out = el("<div></div>");
    form.after(out);
    let photoData = null;
    const done = () => { btn.disabled = false; btn.innerHTML = label; };
    const fail = () => { done(); out.innerHTML = `<div class="alert alert-warning">${esc(S.photoid_bad_photo)}</div>`; };

    async function analyse(dataUrl) {
      photoData = dataUrl;
      preview.src = dataUrl; preview.classList.remove("d-none");
      btn.disabled = true; btn.textContent = S.photoid_working;
      out.innerHTML = `<p class="text-muted">${esc(S.photoid_working)}</p>`;
      const r = await recognise(await shrink(dataUrl, 384, 0.95), false);
      if (r.error) { fail(); return; }
      const list = await named(r), sure = list.length > 0 && list[0].raw >= r.threshold;
      const saveBtn = (c, cls) => `<button type="button" class="btn ${cls} w-100 mt-2" data-save="${c.s.id}"><span class="msi">add</span>${esc(S.save_catch)}</button>`;
      let html = sure
        ? `<h2 class="h5">${esc(S.photoid_likely)}</h2><div class="row row-cols-1 g-3 mb-2">${card(list[0].s)}</div>
           <p><span class="chip solid">${esc(fmt(S.photoid_sure, "p", list[0].p))}</span></p>${saveBtn(list[0], "btn-coral")}<h3 class="h6 mt-4">${esc(S.photoid_others)}</h3>`
        : `<div class="alert alert-info">${esc(S.photoid_unsure)}</div>`;
      html += `<div class="row row-cols-2 g-3">${list.slice(sure ? 1 : 0).map((c) => card(c.s,
        `<div class="small text-muted mt-1">${c.p}%</div>${saveBtn(c, "btn-sm btn-outline-primary")}`)).join("")}</div>`;
      out.innerHTML = html; done(); out.scrollIntoView({ behavior: "smooth" });
      out.querySelectorAll("[data-save]").forEach((b) => (b.onclick = async () => {
        const small = await shrink(photoData, 800, 0.75); // the photo goes with the catch
        await tx("draft", "readwrite", (s) => s.put(small, "photo"));
        location.href = `/sighting?species_id=${b.dataset.save}&draft=1`;
      }));
    }

    input.addEventListener("change", () => {
      out.innerHTML = "";
      if (input.files[0]) { preview.src = URL.createObjectURL(input.files[0]); preview.classList.remove("d-none"); }
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!input.files[0]) return;
      try { await analyse(await shrink(input.files[0], 1600, 0.92)); } catch (err) { fail(); }
    });

    // ----- live camera: names what it sees while you point; "capture" gives the careful answer -----
    live.addEventListener("click", async () => {
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } } });
      } catch (err) { out.innerHTML = `<div class="alert alert-warning">${esc(S.camera_denied)}</div>`; return; }
      const view = el(`<div class="live-view"><video playsinline muted autoplay></video>
        <div class="live-panel"><div class="live-name" aria-live="polite">${esc(S.live_hint)}</div>
        <div class="d-flex gap-2"><button type="button" class="btn btn-coral flex-grow-1" data-shot><span class="msi">photo_camera</span>${esc(S.capture)}</button>
        <button type="button" class="btn btn-light" data-close><span class="msi">close</span>${esc(S.close)}</button></div></div></div>`);
      document.body.appendChild(view);
      const video = view.querySelector("video"), name = view.querySelector(".live-name");
      video.srcObject = stream; video.play().catch(() => {});
      let open = true;
      const stop = () => { open = false; stream.getTracks().forEach((t) => t.stop()); view.remove(); };
      view.querySelector("[data-close]").onclick = stop;
      view.querySelector("[data-shot]").onclick = () => {
        if (!video.videoWidth) return;
        const shot = canvasFrom(video, video.videoWidth, video.videoHeight, 1600, 0.92);
        stop(); analyse(shot).catch(fail);
      };
      const pause = (ms) => new Promise((r) => setTimeout(r, ms));
      while (open) {
        if (video.videoWidth) {
          const r = await recognise(canvasFrom(video, video.videoWidth, video.videoHeight, 384, 0.9), true);
          if (!open) break;
          if (!r.error) {
            const list = await named(r);
            name.innerHTML = list.length && list[0].raw >= r.threshold
              ? `<strong>${esc(sName(list[0].s))}</strong><br><em>${esc(list[0].s.s)}</em> · ${list[0].p}%` : esc(S.live_unsure);
          }
        }
        await pause(600); // let the phone breathe between looks
      }
    });
  }

  // ---------- catch log ----------
  const norm = (s) => (s || "").toString().toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, "");
  const csvCell = (v) => /[",\n]/.test(String(v == null ? "" : v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v == null ? "" : v);

  function catchCard(r, controls) {
    const size = [r.count ? `${r.count} ${S.fish_count_unit}` : "", r.kg ? `${r.kg} kg` : ""].filter(Boolean).join(" · ");
    return `<div class="iso-card pad mb-3">${r.photo ? `<img src="${r.photo}" class="img-fluid rounded mb-2" alt="">` : ""}
      <strong class="d-block">${r.speciesId ? `<a href="/species/${r.speciesId}">${esc(r.species)}</a>` : esc(r.species)}</strong>
      ${r.scientific ? `<em class="d-block small">${esc(r.scientific)}</em>` : ""}
      <small class="text-muted d-block">${esc(r.place)} · ${esc(r.date)}${size ? " · " + esc(size) : ""}</small>
      ${r.notes ? `<div class="small">${esc(r.notes)}</div>` : ""}
      ${controls ? `<div class="d-flex gap-2 mt-2"><button type="button" class="btn btn-sm btn-primary" data-share="${r.id}"><span class="msi">share</span>${esc(S.share)}</button>
      <button type="button" class="btn btn-sm btn-outline-secondary" data-del="${r.id}">${esc(S.delete)}</button></div>` : ""}</div>`;
  }

  async function catchLog() {
    const form = $("#sighting-form"); if (!form) return;
    const page = form.parentElement;
    const title = page.querySelector("h1"); if (title) title.textContent = S.my_catches;
    const intro = page.querySelector("p.text-muted"); if (intro) intro.textContent = S.local_sighting_intro;
    const submit = form.querySelector('button[type="submit"]'); submit.textContent = S.save_catch;
    submit.before(el(`<div class="row g-3 mb-3"><div class="col-6"><label class="form-label" for="count">${esc(S.fish_count)}</label>
      <input class="form-control" id="count" name="count" type="number" min="1" step="1" inputmode="numeric"></div>
      <div class="col-6"><label class="form-label" for="kg">${esc(S.weight_kg)}</label>
      <input class="form-control" id="kg" name="kg" type="number" min="0" step="0.1" inputmode="decimal"></div></div>`));
    const who = form.elements.observer_name; if (who) who.closest(".mb-3").remove();
    const species = await allSpecies(), params = new URLSearchParams(location.search);
    const chosen = species.find((s) => s.id === +params.get("species_id"));
    const nameBox = form.elements.species_text;
    if (chosen && nameBox) nameBox.value = sName(chosen);
    let draft = params.get("draft") ? await tx("draft", "readonly", (s) => s.get("photo")) : null;
    if (draft) form.elements.photo.closest(".mb-3").prepend(el(`<img src="${draft}" class="img-fluid rounded mb-2" alt="">`));
    const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
    const setDefaults = () => {
      form.elements.observed_on.max = form.elements.observed_on.value = today();
      form.elements.location.value = params.get("location") || localStorage.getItem("mv-harbour") || "";
    };
    setDefaults();

    const list = el('<div class="mt-4"></div>');
    form.after(list);
    async function render() {
      const all = await catches.all();
      if (!all.length) { list.innerHTML = `<p class="text-muted">${esc(S.no_catches)}</p>`; return; }
      const groups = {};
      all.forEach((r) => (groups[r.place] = groups[r.place] || []).push(r));
      list.innerHTML = `<button type="button" class="btn btn-outline-primary w-100 mb-3" data-export><span class="msi">upload_file</span>${esc(S.export_csv)}</button>`
        + Object.keys(groups).sort().map((place) => `<h2 class="section-title"><span class="msi">anchor</span>${esc(place)} <span class="chip">${groups[place].length}</span></h2>`
          + groups[place].map((r) => catchCard(r, true)).join("")).join("");
      list.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => { if (confirm(S.confirm_delete)) { await catches.remove(+b.dataset.del); render(); } }));
      list.querySelectorAll("[data-share]").forEach((b) => (b.onclick = () => {
        const r = all.find((x) => x.id === +b.dataset.share);
        MeenVazhiApp.share(["MeenVazhi", r.species, r.scientific, r.place, r.date, r.count ? `${r.count} ${S.fish_count_unit}` : "",
          r.kg ? `${r.kg} kg` : "", r.notes].filter(Boolean).join("\n"), r.photo || "");
      }));
      // same columns as data/manual/literature_records.csv, so the team can import catches on the website
      list.querySelector("[data-export]").onclick = () => {
        const head = "source_code,scientific_name,location_slug,month,year,evidence_type,confidence,quantity_kg,page_ref,notes";
        const rows = all.map((r) => ["COMMUNITY_SIGHTINGS", r.scientific || "", r.slug, +r.date.slice(5, 7), +r.date.slice(0, 4),
          "field_observation", "low", r.kg || "", `phone catch log #${r.id} ${r.date}`, r.scientific ? r.notes : `${r.species}. ${r.notes}`].map(csvCell).join(","));
        MeenVazhiApp.share([head, ...rows].join("\n"), "");
      };
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!form.reportValidity()) return;
      const v = (n) => (form.elements[n] ? form.elements[n].value.trim() : "");
      const typed = v("species_text");
      const match = (chosen && norm(typed) === norm(sName(chosen))) ? chosen : species.find((s) => s.k.some((n) => norm(n) === norm(typed)));
      const option = form.elements.location.selectedOptions[0];
      const rec = { species: typed, speciesId: match ? match.id : null, scientific: match ? match.s : "", slug: v("location"),
        place: option ? option.textContent.trim() : v("location"), date: v("observed_on"), count: v("count"), kg: v("kg"), notes: v("notes") };
      try { if (form.elements.photo.files[0]) rec.photo = await shrink(form.elements.photo.files[0], 800, 0.75); else if (draft) rec.photo = draft; } catch (err) {}
      try {
        await catches.add(rec);
        localStorage.setItem("mv-harbour", rec.slug);
        await tx("draft", "readwrite", (s) => s.delete("photo"));
        draft = null; form.reset(); setDefaults(); form.querySelectorAll("img").forEach((i) => i.remove());
        await render(); alert(S.saved_local);
      } catch (err) { alert(S.save_failed_full); }
    });
    render();
  }

  // On a harbour's page: what you have caught there.
  async function harbourCatches(slug) {
    const mine = (await catches.all()).filter((r) => r.slug === slug);
    const host = $("main .container"); if (!host) return;
    const box = el(`<section class="iso-card pad mb-3"><div class="d-flex justify-content-between align-items-center gap-2 flex-wrap">
      <h2 class="h6 mb-0"><span class="msi">add_a_photo</span> ${esc(S.harbour_catches)} <span class="chip">${mine.length}</span></h2>
      <a class="btn btn-sm btn-coral" href="/sighting?location=${esc(slug)}"><span class="msi">add</span>${esc(S.save_catch)}</a></div>
      <div class="mt-3">${mine.slice(0, 5).map((r) => catchCard(r, false)).join("")}</div></section>`);
    const strip = host.querySelector(".month-strip");
    if (strip) strip.before(box); else host.prepend(box);
  }

  if (path === "/identify") identify();
  else if (path === "/photo-id") photoId();
  else if (path === "/sighting") catchLog();
  else if (path.startsWith("/location/")) harbourCatches(path.split("/")[2]);

  // ---------- identify by features ----------
  async function identify() {
    const form = $("#identify-form"); if (!form) return;
    const q = new URLSearchParams(location.search);
    for (const [k, v] of q) {
      const field = form.elements[k]; if (!field) continue;
      if (field.tagName === "SELECT") field.value = v;
      else form.querySelectorAll(`input[name="${k}"]`).forEach((r) => (r.checked = r.value === v));
    }
    form.querySelectorAll("input, select").forEach((f) => f.addEventListener("change", () => {
      const params = new URLSearchParams(new FormData(form));
      [...params.keys()].forEach((k) => { if (!params.get(k)) params.delete(k); });
      location.search = params.toString();
    }));
    const f = { shape: q.get("shape"), size: q.get("size"), water: q.get("water"), location: q.get("location"), month: +q.get("month") || 0 };
    if (!(f.shape || f.size || f.water || f.location)) return;
    const [rows, species] = await Promise.all([json("/identify.json"), allSpecies()]);
    const byId = new Map(species.map((s) => [s.id, s]));
    const hit = rows.filter((r) => (!f.shape || r.shape === f.shape) && (!f.size || r.size === f.size) && (!f.water || r.water === f.water)
      && (!f.location || (r.loc[f.location] !== undefined && (!f.month || r.loc[f.location] & (1 << f.month)))));
    hit.sort((a, b) => b.n - a.n);
    while (form.nextElementSibling) form.nextElementSibling.remove();
    form.after(el(`<div><h2 class="h5">${esc(fmt(S.n_matches, "n", hit.length))}</h2>${hit.length
      ? `<div class="row row-cols-2 row-cols-md-3 g-3">${hit.slice(0, 60).map((r) => card(byId.get(r.id))).join("")}</div>`
      : `<div class="alert alert-light border">${esc(S.no_results)}</div>`}<p class="disclaimer mt-3">${esc(S.identify_note)}</p></div>`));
  }
})();
