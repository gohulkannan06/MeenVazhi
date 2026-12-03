/* Leaflet map of MeenVazhi locations. Expects MV_LOCATIONS, MV_COUNTS, MV_MONTH, MV_LANG. */
window.MV = window.MV || {};

MV.drawMap = function (elementId) {
  const el = document.getElementById(elementId);
  if (!el || typeof L === "undefined") return;
  const map = L.map(el, { scrollWheelZoom: false });
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 16,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  const counts = window.MV_COUNTS || {};
  const max = Math.max(1, ...Object.values(counts));
  const bounds = [];
  (window.MV_LOCATIONS || []).forEach(function (loc) {
    const n = counts[loc.slug] || 0;
    const radius = 7 + 18 * Math.sqrt(n / max);
    const name = MV_LANG === "ta" ? loc.name_ta || loc.name_en : loc.name_en;
    const other = MV_LANG === "ta" ? loc.name_en : loc.name_ta;
    const url = "/location/" + loc.slug + "?month=" + (window.MV_MONTH || 1);
    L.circleMarker([loc.lat, loc.lon], {
      radius: radius, color: "#08465c", weight: 2, fillColor: "#3fa7c4", fillOpacity: 0.75,
    })
      .addTo(map)
      .bindPopup(
        '<strong>' + name + "</strong><br><small>" + (other || "") + "</small><br>" +
        n + " species · <a href=\"" + url + "\">→</a>"
      )
      .bindTooltip(name);
    bounds.push([loc.lat, loc.lon]);
  });
  if (bounds.length) map.fitBounds(bounds, { padding: [30, 30] });
  return map;
};
