/* Sea-conditions card: calls the free Open-Meteo Marine API from the browser (CORS, no key). */
(function () {
  const card = document.getElementById("weather-card");
  if (!card) return;
  const out = card.querySelector(".weather-values");
  const S = window.MV_STRINGS || { wave: "Wave height", swell: "Swell" };
  const url = "https://marine-api.open-meteo.com/v1/marine?latitude=" + card.dataset.lat +
    "&longitude=" + card.dataset.lon + "&current=wave_height,swell_wave_height,wave_period&timezone=Asia%2FKolkata";
  if (!navigator.onLine) { out.textContent = "—"; return; }
  fetch(url)
    .then(r => (r.ok ? r.json() : Promise.reject(r.status)))
    .then(d => {
      const c = d.current || {};
      out.innerHTML =
        S.wave + ": <strong>" + (c.wave_height ?? "—") + " m</strong>" +
        (c.wave_period ? " · " + c.wave_period + " s" : "") + "<br>" +
        S.swell + ": <strong>" + (c.swell_wave_height ?? "—") + " m</strong>" +
        '<br><span class="text-muted">Open-Meteo · ' + (c.time || "").replace("T", " ") + "</span>";
    })
    .catch(() => { out.textContent = "—"; });
})();
