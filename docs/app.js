"use strict";

const PAGE = 60;
const BLUE = "#1f6fce", ORANGE = "#e0601b";
const $ = (id) => document.getElementById(id);
const make = (tag, text, props = {}) => Object.assign(document.createElement(tag), text === undefined ? {} : { textContent: text }, props);

let data, byId, groupOf, shown = [], limit = PAGE, selected = null;

/* Map ------------------------------------------------------------------ */

const map = L.map("map", { worldCopyJump: true, minZoom: 1, zoomControl: false, preferCanvas: true }).setView([24, 20], 2);
L.control.zoom({ position: "topright" }).addTo(map);
L.control.scale({ imperial: false, position: "bottomright" }).addTo(map);
map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
map.createPane("land").style.zIndex = 150;
map.createPane("radar").style.zIndex = 350;
map.createPane("chosen").style.zIndex = 450;
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 17, minZoom: 5, className: "streets",
  attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
}).addTo(map);
const marks = L.layerGroup().addTo(map);

/* A radar image is not north-up. This layer turns and stretches it onto its four corners on the map. */
const RadarImage = L.Layer.extend({
  initialize(url, corners) { this.url = url; this.corners = corners; },
  onAdd(target) {
    this.image = L.DomUtil.create("img", "radar leaflet-zoom-hide", target.getPane("radar"));
    this.image.alt = "";
    this.image.onload = () => this.place();
    this.image.src = this.url;
    target.on("zoomend viewreset", this.place, this);
  },
  onRemove(target) { this.image.remove(); target.off("zoomend viewreset", this.place, this); },
  place() {
    const { naturalWidth: w, naturalHeight: h } = this.image;
    if (!w || !this._map) return;
    const [p, q, r, t] = this.corners.map((c) => this._map.latLngToLayerPoint(c));
    // Projective transform that sends the image corners to p (top left), q, r and t (clockwise)
    const ax = q.x - r.x, ay = q.y - r.y, bx = t.x - r.x, by = t.y - r.y;
    const sx = p.x - q.x + r.x - t.x, sy = p.y - q.y + r.y - t.y, d = ax * by - bx * ay;
    const g = (sx * by - bx * sy) / d, k = (ax * sy - sx * ay) / d;
    const across = [q.x - p.x + g * q.x, q.y - p.y + g * q.y, 0, g].map((v) => v / w);
    const down = [t.x - p.x + k * t.x, t.y - p.y + k * t.y, 0, k].map((v) => v / h);
    this.image.style.transform = `matrix3d(${[...across, ...down, 0, 0, 1, 0, p.x, p.y, 0, 1].join(",")})`;
  },
});
let picture = null, outline = null;

function corners(scene) {
  // The archive lists the corners as bottom left, bottom right, top right, top left. Here: clockwise from top left
  return scene.ring.map(([x, y]) => [y, x]).reverse();
}

function drawMarks() {
  marks.clearLayers();
  const near = map.getZoom() >= 8;
  for (const s of shown) {
    const style = { color: BLUE, weight: 1, fillColor: BLUE, fillOpacity: near ? 0 : 0.55, opacity: near ? 0.6 : 0.9 };
    const mark = near ? L.polygon(s.ring.map(([x, y]) => [y, x]), style) : L.circleMarker([s.lat, s.lon], { ...style, radius: 4.5 });
    mark.on("click", () => open(s.id)).bindTooltip(`${s.place}, ${s.mode}, ${day(s)}`, { sticky: true });
    marks.addLayer(mark);
  }
}

/* Words ---------------------------------------------------------------- */

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "June", "July", "Aug", "Sept", "Oct", "Nov", "Dec"];
const day = (s) => `${+s.time.slice(8, 10)} ${MONTHS[+s.time.slice(5, 7) - 1]} ${s.time.slice(0, 4)}`;
const size = (mb) => mb === null ? "" : mb >= 1000 ? `${(mb / 1000).toFixed(1)} GB` : `${mb} MB`;
const link = (s, end) => `${data.root}${s.folder}/${s.id}_${end}`;
const ENDINGS = { GRD: "GRD.tif", SLC: "SLC.tif", CSI: "CSI.tif", VID: "VID.mp4" };
const MEANING = { GRD: "Brightness, ready for a map", SLC: "Complex data, with phase", CSI: "Colour by viewing angle", VID: "Video of the pass" };

function kilometres(s) {
  const side = ([x1, y1], [x2, y2]) => Math.hypot((x2 - x1) * 111.2 * Math.cos((s.lat * Math.PI) / 180), (y2 - y1) * 111.2);
  const short = (v) => (v < 10 ? v.toFixed(1) : Math.round(v));
  return `${short(side(s.ring[0], s.ring[1]))} × ${short(side(s.ring[1], s.ring[2]))} km`;
}

/* List ----------------------------------------------------------------- */

function filter() {
  const words = $("text").value.trim().toLowerCase();
  shown = data.scenes.filter((s) =>
    (!words || s.place.toLowerCase().includes(words) || s.id.toLowerCase().includes(words))
    && (!$("mode").value || s.mode === $("mode").value)
    && (!$("satellite").value || s.satellite === $("satellite").value)
    && (!$("from").value || s.time.slice(0, 10) >= $("from").value)
    && (!$("to").value || s.time.slice(0, 10) <= $("to").value)
    && (!$("complex").checked || "SLC" in s.files)
    && (!$("again").checked || groupOf.has(s.id)));
  limit = PAGE;
  drawList();
  drawMarks();
}

function drawList() {
  $("count").textContent = shown.length === 1 ? "1 image" : `${shown.length} images`;
  $("list").replaceChildren(...shown.slice(0, limit).map((s) => {
    const row = make("button", undefined, { type: "button", className: "row" });
    row.append(make("b", s.place), make("span", day(s)), make("span", s.mode), make("span", `${s.satellite}, ${s.incidence.toFixed(0)}°`));
    row.onclick = () => open(s.id);
    const item = make("li");
    item.append(row);
    return item;
  }));
  if (!shown.length) $("list").append(make("li", "Nothing fits these filters. Remove one to see more.", { style: "padding: 8px 20px" }));
  $("more").hidden = shown.length <= limit;
}

/* One image ------------------------------------------------------------ */

function table(head, rows) {
  const t = make("table"), first = t.insertRow();
  head.forEach((h) => first.append(make("th", h, { scope: "col" })));
  for (const cells of rows) {
    const r = t.insertRow();
    cells.forEach((c) => { const cell = r.insertCell(); cell.append(c); });
  }
  return t;
}

function repeats(s) {
  const group = groupOf.get(s.id);
  if (!group) return [];
  const rows = group.images.map((image) => {
    const other = byId.get(image.id);
    const name = image.id === s.id ? make("span", day(other), { className: "now" })
      : make("button", day(other), { type: "button", onclick: () => open(image.id) });
    const apart = image.baseline === undefined ? ("SLC" in other.files ? "first image" : "no complex data") : `${image.baseline.toLocaleString("en")} m`;
    return [name, other.satellite, `${+image.days.toFixed(1)} d`, apart];
  });
  const pairs = group.pairs === 0 ? "No pair from different passes fits for interferometry."
    : group.pairs === 1 ? "One pair fits for interferometry by its geometry." : `${group.pairs} pairs fit for interferometry by their geometry.`;
  return [make("h3", "Same view"), table(["Date", "Satellite", "Later by", "Orbit distance"], rows), make("p", pairs, { style: "margin-top: 8px" })];
}

function open(id, move = true) {
  const s = byId.get(id);
  if (!s) return;
  selected = s;
  history.replaceState(null, "", `#${s.id}`);
  const back = make("button", "Back to the list", { type: "button", className: "plain", onclick: close });
  const image = make("img", undefined, { src: link(s, "THM.png"), alt: `Radar image of ${s.place}`, loading: "eager" });
  image.onerror = () => image.remove();
  const facts = make("dl");
  for (const [k, v] of [["Taken", `${day(s)}, ${s.time.slice(11, 16)} UTC`], ["Satellite", `ICEYE-${s.satellite}`], ["Covers", kilometres(s)],
    ["Angle", `${s.incidence.toFixed(1)}° from the vertical`], ["Direction", `${s.orbit}, looking ${s.look}`], ["Centre", `${s.lat}, ${s.lon}`]])
    facts.append(make("dt", k), make("dd", v));
  const files = table(["File", "What it holds", "Size"], Object.entries(s.files).map(([k, mb]) =>
    [make("a", k, { href: link(s, ENDINGS[k]) }), MEANING[k], size(mb)]));
  const path = `/vsicurl/${link(s, "GRD.tif")}`;
  const copy = make("button", "Copy", { type: "button", className: "plain" });
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(path); copy.textContent = "Copied"; } catch { copy.textContent = "Select the text above"; }
    setTimeout(() => { copy.textContent = "Copy"; }, 2000);
  };
  $("detail").replaceChildren(back, make("h2", s.place), make("p", `${s.mode} (${s.code})`), image, facts, ...repeats(s), make("h3", "Files"), files,
    make("h3", "Open in QGIS without downloading"), make("small", "Layer, Add Raster Layer, then paste this as the source:"), make("code", path), copy,
    make("h3", "Image name"), make("code", s.id));
  $("detail").hidden = false;
  $("search").hidden = true;
  if (picture) picture.remove();
  if (outline) outline.remove();
  picture = new RadarImage(link(s, "THM.png"), corners(s)).addTo(map);
  outline = L.polygon(s.ring.map(([x, y]) => [y, x]), { pane: "chosen", renderer: L.svg({ pane: "chosen" }), color: ORANGE, weight: 2.5, fill: false, interactive: false }).addTo(map);
  if (move) map.fitBounds(outline.getBounds(), { padding: [30, 30], maxZoom: 14, animate: false });
  if (matchMedia("(min-width: 821px)").matches) $("panel").scrollTop = 0;
  else window.scrollTo(0, 0);
  back.focus({ preventScroll: true });
}

function close() {
  selected = null;
  history.replaceState(null, "", location.pathname + location.search);
  $("detail").hidden = true;
  $("search").hidden = false;
  if (picture) picture.remove();
  if (outline) outline.remove();
  picture = outline = null;
}

/* Start ---------------------------------------------------------------- */

async function start() {
  const get = async (name) => { const r = await fetch(name); if (!r.ok) throw new Error(`${name}: ${r.status}`); return r.json(); };
  const [index, land] = await Promise.all([get("data/scenes.json"), get("data/land.json")]);
  data = index;
  L.geoJSON(land, { pane: "land", interactive: false, renderer: L.svg({ pane: "land" }), style: { stroke: false, fillColor: "#fbfaf7", fillOpacity: 1 } }).addTo(map);
  byId = new Map(data.scenes.map((s) => [s.id, s]));
  groupOf = new Map(data.repeats.flatMap((g) => g.images.map((i) => [i.id, g])));
  const sum = data.summary, month = (d) => `${MONTHS[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  $("intro").textContent = `An unofficial index of ${sum.scenes} free images from ${sum.satellites} satellites, ${month(sum.first)} to ${month(sum.last)}.`;
  $("updated").textContent = data.updated;
  for (const [mode, n] of Object.entries(sum.modes)) $("mode").append(make("option", `${mode} (${n})`, { value: mode }));
  const satellites = [...new Set(data.scenes.map((s) => s.satellite))].sort((a, b) => a.slice(1) - b.slice(1));
  for (const s of satellites) $("satellite").append(make("option", s, { value: s }));
  $("from").min = $("to").min = sum.first;
  $("from").max = $("to").max = sum.last;
  $("filters").addEventListener("input", filter);
  $("filters").addEventListener("submit", (e) => e.preventDefault());
  $("more").onclick = () => { limit += PAGE; drawList(); };
  let near = map.getZoom() >= 8;
  map.on("zoomend", () => { if ((map.getZoom() >= 8) !== near) { near = !near; drawMarks(); } });
  addEventListener("hashchange", () => open(location.hash.slice(1)));
  filter();
  if (location.hash) open(location.hash.slice(1));
}

start().catch((error) => {
  $("intro").textContent = "The index could not be loaded. If you opened this file directly, run “openmap serve” instead.";
  console.error(error);
});
