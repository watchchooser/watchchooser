/* Shared by index.html, watch.html, compare.html and admin.html.
 *
 * Every attribute is in one of three states:
 *   value    confirmed value                  w[k] is set
 *   unknown  not published / not found yet   w[k] is missing or null
 *   na       not applicable to this watch     k is listed in w.na   (e.g. battery life on an automatic)
 * w.src[k], when present, says where a value came from if not the maker's own page
 * ("calibre:NH35", an article URL, or "community" after an approved correction).
 */
(function () {
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const yesNo = v => v === true ? "Yes" : v === false ? "No" : v;
const FIELDS = [
 // group, key, label, type, unit
 ["Identity", "ref", "Reference", "str"], ["Identity", "kind", "Watch type", "str"], ["Identity", "gender", "Men's / women's", "str"], ["Identity", "limited", "Limited edition", "num", "pieces"], ["Identity", "engraving_choices", "Engraving choices", "num"],
 ["Case", "size", "Case diameter", "num", "mm"], ["Case", "case_width", "Case width", "num", "mm"], ["Case", "case_length", "Case length", "num", "mm"], ["Case", "l2l", "Lug to lug", "num", "mm"], ["Case", "thick", "Thickness", "num", "mm"], ["Case", "thick_by_mov", "Thickness by movement", "str"],
 ["Case", "lug", "Lug width", "num", "mm"], ["Case", "weight", "Total weight", "num", "g"], ["Case", "shape", "Case shape", "str"],
 ["Case", "mat", "Case material", "str"], ["Case", "caseback", "Caseback", "str"], ["Case", "caseback_screw", "Screw-down caseback", "bool"],
 ["Case", "screw_crown", "Screw-down crown", "bool"], ["Case", "wr", "Water resistance", "num", "m"], ["Case", "bezel", "Bezel", "str"],
 ["Crystal", "crystal", "Crystal material", "str"], ["Crystal", "crystal_shape", "Crystal shape", "str"],
 ["Dial", "display", "Display (analog / digital)", "str"], ["Dial", "dial_color", "Dial color", "list"], ["Dial", "dial_mat", "Dial material", "str"], ["Dial", "markers", "Numerals & markers", "list"],
 ["Dial", "date_fn", "Day / date", "str"],
 ["Movement", "mov", "Movement type", "str"], ["Movement", "mov_model", "Movement (calibre)", "str"], ["Movement", "mov_maker", "Movement maker", "str"],
 ["Movement", "freq", "Frequency", "num", "bph"], ["Movement", "pr", "Power reserve", "num", "h"], ["Movement", "hand_wind", "Hand winding", "bool"], ["Movement", "hacking", "Hacking seconds", "bool"],
 ["Movement", "battery", "Battery life", "num", "years"],
 ["Movement", "jewels", "Jewels", "num"], ["Movement", "mov_h", "Movement height", "num", "mm"], ["Movement", "lift", "Lift angle (degrees)", "num"], ["Movement", "accuracy", "Rated accuracy", "str"],
 ["Functions", "comps", "Complications", "list"],
 ["Strap", "strap", "Strap / bracelet", "list"], ["Strap", "micro_adj", "Micro-adjustment", "bool"],
 ["Origin", "country", "Country", "str"], ["Origin", "price", "Price", "num", "$"],
].map(([group, k, label, type, unit]) => ({group, k, label, type, unit}));
/* movement details known only for some calibres: their rows are left out rather than shown as Unknown */
const OPTIONAL = ["jewels", "mov_h", "lift", "accuracy", "case_width", "case_length", "thick_by_mov"];
const BY_KEY = Object.fromEntries(FIELDS.map(f => [f.k, f]));
/** Water-resistance bands for the finder's multi-select: [from (m), up to but not including (m), label]. */
const WR_BANDS = [[0, 100, "Under 100 m"], [100, 200, "100–199 m"], [200, 300, "200–299 m"], [300, Infinity, "300 m and up"]];

function state(w, k) {
 if ((w.na || []).includes(k)) return "na";
 const v = w[k];
 return v == null || v === "" || (Array.isArray(v) && !v.length) ? "unknown" : "value";
}
function fmt(w, k) {
 const f = BY_KEY[k], v = w[k];
 if (k === "price") return priceText(w);
 if (f && f.type === "bool") return yesNo(v);
 if (Array.isArray(v)) return v.join(", ");
 if (k === "freq") return Number(v).toLocaleString() + " bph (" + (v / 7200).toFixed(v % 7200 ? 1 : 0) + " Hz)";
 if (k === "battery") return v + (v == 1 ? " year" : " years");
 return f && f.unit && f.unit !== "$" ? v + " " + f.unit : String(v);
}
function srcNote(w, k) {
 const s = w.src && w.src[k];
 if (!s) return "";
 const label = s.startsWith("calibre:") ? "From the published spec of calibre " + s.slice(8)
  : s === "community" ? "Corrected by the community" : "Source: " + s;
 const mark = s.startsWith("calibre:") ? "c" : s === "community" ? "✓" : "†";
 if (/^https?:\/\//.test(s)) return `<sup class="srcm" title="${esc(label)}"><a href="${esc(s)}" target="_blank" rel="noopener nofollow" style="color:inherit;text-decoration:none">${mark}</a></sup>`;
 return `<sup class="srcm" title="${esc(label)}">${mark}</sup>`;
}
/** Credit line for third-party databases whose values appear on this watch (Dials requires a link to the model page). */
function attribution(w) {
 const urls = [...new Set(Object.values(w.src || {}).filter(u => /^https?:\/\//.test(u)))];
 const link = u => `<a href="${esc(u)}" target="_blank" rel="noopener nofollow">${esc(u.replace(/^https?:\/\/(www\.)?/, "").split("/")[0])}</a>`;
 const dials = urls.filter(u => /(^|\.)dials\.co\//.test(u.replace(/^https?:\/\//, "")));
 const tpp = urls.filter(u => u.includes("timepiecepedia.com"));
 const other = urls.filter(u => !dials.includes(u) && !tpp.includes(u));
 const parts = [];
 if (dials.length) parts.push(`Some specifications from <a href="${esc(dials[0])}" target="_blank" rel="noopener nofollow">Dials</a>`);
 if (tpp.length) parts.push(`some from <a href="${esc(tpp[0])}" target="_blank" rel="noopener nofollow">Timepiecepedia</a> (CC0)`);
 if (other.length) parts.push(`some from ${other.map(link).join(", ")}`);
 return parts.length ? `<p class="legend">† ${parts.join("; ")}.</p>` : "";
}
/** HTML for one attribute, showing all three states distinctly. */
const matOfW = w => w.mat ? (w.mat.split(/[ ,(]/)[0] === "Stainless" ? "Stainless steel" : w.mat) : null;
const BOOL_X = {screw_crown: 1, caseback_screw: 1};
/** The finder URL that lists watches sharing this attribute value (null when the attribute has no filter). */
function filterLink(w, k) {
 const v = w[k]; if (state(w, k) !== "value") return null;
 const q = p => "/?" + new URLSearchParams(p).toString();
 const n = Number(v), first = String(v).split(" ")[0];
 if (k === "brand") return brandUrl(v);
 if (k === "country") return q({country: v});
 if (k === "mat") return q({mat: matOfW(w)});
 if (k === "mov") return q({mov: first});
 if (k === "lug") return q({lug: v});
 if (k === "wr") { const b = WR_BANDS.find(b => n >= b[0] && n < b[1]); return b ? q({wrb: b[0]}) : null }
 if (k === "display") return q({disp: v});
 if (k === "mov_model") { const c = calKey(v); return c ? q({cal: c}) : null }
 if (k === "size" && n) return q({smin: n - 0.5, smax: n + 0.5});
 if (k === "thick" && n) return q({tmin: n - 0.3, tmax: n + 0.3});
 if (k === "l2l" && n) return q({l2l: n});
 if (["dial_color", "mov_maker", "crystal", "caseback", "bezel", "date_fn"].includes(k)) return q({["x_" + k]: Array.isArray(v) ? v[0] : v});
 if (BOOL_X[k] && v === true) return q({["x_" + k]: 1});
 if ((k === "pr" || k === "freq") && n) return q({["x_" + k]: n});
 return null;
}
/** Variant carousel on a watch page: previous/next buttons, dots (or a counter when there are many), swipe and arrow keys.
 *  root = the .car element; go(i, user) shows variant i; getCur() says which one is showing. Returns {sync(i)}. */
/** Calibre family from the free-text movement field: "Seiko NH35A" / "NH35" -> "Seiko NH35", "ETA 2824-2" -> "ETA 2824".
 *  Returns null when the text doesn't name a recognisable calibre. */
const CAL_MAKERS = ["Miyota", "Seiko", "Sellita", "ETA", "Ronda", "Soprod", "Valjoux", "Unitas", "Seagull", "Hangzhou", "La Joux-Perret", "Landeron", "Dixmont", "Peacock", "Citizen", "Vostok", "Swiss Tech", "Sea-Gull", "Orient", "Kenissi", "Concepto", "STP", "Technotime", "Dubois Dépraz", "Habring", "Zenith", "Rolex", "Omega", "Tudor", "Longines", "Tissot", "Hamilton", "Certina", "Mido", "Grand Seiko", "Bulova", "Epson", "Sinn", "Nomos", "Glashütte", "Christopher Ward", "Ochs und Junior"];
const CAL_BARE = {"2824": "ETA", "2892": "ETA", "2836": "ETA", "2671": "ETA", "7750": "ETA", "7001": "ETA", "6497": "ETA", "6498": "ETA", "2804": "ETA", "9015": "Miyota", "9039": "Miyota", "9075": "Miyota", "9100": "Miyota", "8215": "Miyota", "8315": "Miyota", "821A": "Miyota", "8205": "Miyota", "8285": "Miyota", "9019": "Miyota", "90S5": "Miyota", "90S6": "Miyota", "2035": "Miyota", "2115": "Miyota", "2105": "Miyota"};
function calKey(t) {
 if (!t) return null;
 const s = String(t).toUpperCase();
 let m = s.match(/\b(NH|NE|VH|VK|VD|VS|PC|YN|PE|VX|VR|VT)\s?-?(\d{2})[A-Z]?\b/);
 if (m) return "Seiko " + m[1] + m[2];
 if ((m = s.match(/\bSW\s?-?(\d{3,4})/))) return "Sellita SW" + m[1];
 let mk = null, at = Infinity;   // the maker named first in the text ("ETA2824/Sellita SW200" -> ETA)
 for (const k of CAL_MAKERS) { const i = s.indexOf(k.toUpperCase()); if (i >= 0 && (i < at || (i === at && k.length > mk.length))) { mk = k; at = i } }
 if (mk) {
  const rest = s.slice(at + mk.length);
  if ((m = rest.match(/^[\s:#-]*(?:CAL(?:IBRE|IBER)?\.?\s*)?(\d{2}[A-Z]\d|[A-Z]{0,3}\s?-?\d{2,4})/))) return (mk === "Sea-Gull" ? "Seagull" : mk) + " " + m[1].replace(/[\s-]/g, "");
  return null;
 }
 if ((m = s.match(/\b(\d{4}|\d{2}[A-Z]\d|\d{3}A)\b/)) && CAL_BARE[m[1]]) return CAL_BARE[m[1]] + " " + m[1];
 return null;
}

function carousel(root, n, getCur, go) {
 if (!root || n < 2) return {sync() {}};
 const prev = root.querySelector(".carbtn.prev"), next = root.querySelector(".carbtn.next"), dots = root.querySelector(".cardots");
 root.classList.add("multi");
 [prev, next, dots].forEach(b => { if (b) b.hidden = false });
 const many = n > 12;
 if (dots) dots.innerHTML = many ? `<span class="carcount"></span>` : Array.from({length: n}, (_, i) => `<button type="button" data-i="${i}" aria-label="Show variant ${i + 1} of ${n}"></button>`).join("");
 const step = d => go((getCur() + d + n) % n, true);
 if (prev) prev.onclick = e => { e.preventDefault(); step(-1) };
 if (next) next.onclick = e => { e.preventDefault(); step(1) };
 if (dots && !many) dots.onclick = e => { const b = e.target.closest("button[data-i]"); if (b) go(+b.dataset.i, true) };
 root.addEventListener("keydown", e => { if (e.key === "ArrowLeft") { e.preventDefault(); step(-1) } else if (e.key === "ArrowRight") { e.preventDefault(); step(1) } });
 let x0 = null, swiped = false;
 root.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; swiped = false }, {passive: true});
 root.addEventListener("touchend", e => { if (x0 == null) return; const dx = e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > 40) { swiped = true; step(dx < 0 ? 1 : -1) } }, {passive: true});
 root.addEventListener("click", e => { if (swiped) { e.preventDefault(); swiped = false } }, true);   // a swipe is not a click on the maker's link
 return {sync(i) {
  if (!dots) return;
  if (many) { const c = dots.querySelector(".carcount"); if (c) c.textContent = (i + 1) + " / " + n }
  else dots.querySelectorAll("button").forEach((b, j) => { b.classList.toggle("on", j === i); if (j === i) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current") });
 }};
}

function brandUrl(b) {
 let s = String(b).normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/&/g, " and ").replace(/\+/g, " plus ").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
 if (s.length > 80) s = s.slice(0, 80).replace(/-[^-]*$/, "");
 return "/brands/" + s + "/";
}
function cell(w, k) {
 const st = state(w, k);
 if (st === "na") return `<span class="st-na" title="Not applicable to this watch">N/A</span>`;
 if (st === "unknown") return `<span class="st-unk" title="Not published by the maker, or not found yet">Unknown</span>`;
 const link = filterLink(w, k), txt = esc(fmt(w, k));
 return (link ? `<a class="fl" href="${esc(link)}" title="Show watches like this" style="color:inherit;text-decoration:underline dotted">${txt}</a>` : txt) + srcNote(w, k);
}
/** Plain comparable value, for spotting differences between watches. */
const cmpKey = (w, k) => state(w, k) === "value" ? JSON.stringify(w[k]) : state(w, k);

// ---- data ---------------------------------------------------------------------------------------------
async function loadWatches(src) {
 src = src || new URLSearchParams(location.search).get("data") || "/watches.json";   // root-relative: pages live at /, /watches/<brand>/<model>/ ...
 const r = await fetch(src);
 if (!r.ok) throw new Error(src + " was not found (HTTP " + r.status + ")");
 let d = await r.json();
 if (d && Array.isArray(d.parts)) d = (await Promise.all(d.parts.map(p => fetch(new URL(p, new URL(src, location.href)).href).then(r => { if (!r.ok) throw new Error(p + " was not found (HTTP " + r.status + ")"); return r.json() })))).flat();
 d.forEach(w => { if (!w.id) w.id = w.url; w.availability = w.sold_out ? "Sold out" : "Available" });
 await applyOverrides(d);
 return d;
}
// ---- colourways -----------------------------------------------------------------------------------
/* A watch made in several colourways is ONE record whose `variants` each carry `x`, the specs that differ for that
   colourway (dial material, dial colour, case material...), `s`, a slug for links (?v=s), and `id`, the id the
   colourway had when it was listed on its own (also in w.aka, so old corrections and compare lists still find it). */
/** The watch as it is in colourway i: its own specs laid over the main record. */
function vview(w, i) {
 const v = (w.variants || [])[i];
 if (!v || !v.x) return w;
 return Object.assign({}, w, v.x);
}
/** Index of the colourway a ?v= slug (or a colourway's old id) names, or -1. */
function vindex(w, key) {
 if (!key || !w.variants) return -1;
 return w.variants.findIndex(v => v.s === key || v.id === key);
}
/** id -> watch, including the ids colourways had on their own. */
function indexById(watches) {
 const m = new Map();
 for (const w of watches) { m.set(w.id, w); for (const a of w.aka || []) if (!m.has(a)) m.set(a, w) }
 return m;
}
/** Corrections saved with the site (overrides-base.json) plus what changed since, so the database is asked for little.
 *  If the database cannot answer, the saved copy still applies. */
async function fetchOverrides() {
 const get = async u => { try { const r = await fetch(u); return r.ok ? await r.json() : null } catch (e) { return null } };
 const base = await get("/overrides-base.json");
 if (!base || !base.at) return get("/api/overrides");
 const now = await get("/api/overrides?since=" + encodeURIComponent(base.at));
 return now ? mergeOverrides(base, now) : base;
}
function mergeOverrides(base, now) {
 const overrides = Object.assign({}, base.overrides);
 for (const [id, f] of Object.entries(now.overrides || {})) overrides[id] = Object.assign({}, overrides[id], f);
 const a = base.listings || {}, b = now.listings || {}, pub = b.published || [];
 const back = new Set(pub.map(w => w.id)), gone = new Set(b.removed || []);
 const images = new Map([...(base.images || []), ...(now.images || [])].map(i => [i.id + "|" + (i.v || ""), i]));
 return {overrides, images: [...images.values()], pictures_publish: now.pictures_publish,
  listings: {published: [...(a.published || []).filter(w => !gone.has(w.id) && !back.has(w.id)), ...pub],
             removed: [...(a.removed || []).filter(id => !back.has(id)), ...gone]}};
}
/** Approved community corrections are served from /api/overrides and laid over the scraped data. */
async function applyOverrides(watches) {
 const o = await fetchOverrides();
 if (!o) return;
 const L = o.listings || {};                         // held listings the admin published / removed since the last build
 if (L.removed && L.removed.length) { const gone = new Set(L.removed); for (let i = watches.length - 1; i >= 0; i--) if (gone.has(watches[i].id)) watches.splice(i, 1) }
 const have = new Set(watches.map(w => w.id));
 for (const w of L.published || []) if (w && w.id && !have.has(w.id)) { watches.push(w); have.add(w.id) }
 const byId = indexById(watches);
 for (const im of o.images || []) {                  // pictures the admin added for listings that had none
  const w = byId.get(im.id); if (!w || !(im.url === "none" || /^https:\/\//.test(im.url || ""))) continue;   // "none": the picture was wrong, show our logo
  const t = im.v ? (w.variants || []).find(v => v.s === im.v || v.name === im.v) : w;
  if (!t) continue;
  const old = t.image || t.image_url, same = im.v || !old ? [] : (w.variants || []).filter(v => (v.image || v.image_url) === old);
  for (const x of [t, ...same]) { x.image_url = im.url === "none" ? null : im.url; x.image = null }
 }
 for (const [id, fields] of Object.entries(o.overrides || {})) {
  let w = byId.get(id); if (!w) continue;
  if (w.id !== id) {                                 // a correction made to a colourway when it was listed on its own
   const v = w.variants[vindex(w, id)]; if (!v) continue;
   for (const [k, ov] of Object.entries(fields)) if (ov.state === "value") { v.x = v.x || {}; v.x[k] = ov.value }
   continue;
  }
  for (const [k, ov] of Object.entries(fields)) {
   w.na = (w.na || []).filter(x => x !== k);
   if (ov.state === "value") w[k] = ov.value;
   else delete w[k];
   if (ov.state === "na") w.na.push(k);
   w.src = w.src || {};
   if (ov.state === "value" && ov.c) w.src[k] = "community"; else delete w.src[k];   // c: a visitor sent it; our own checks leave no mark
  }
 }
}

/** Watch-level flag: some spec on this watch was corrected by a visitor and approved by the admin. */
const corrected = w => Object.values(w.src || {}).includes("community");
const correctedBadge = w => corrected(w) ? `<span class="cbadge" title="A visitor corrected at least one spec on this watch and the correction was approved">✓ Community-corrected</span>` : "";

// ---- compare list (max 4, remembered in this browser) -------------------------------------------------
const CMP_KEY = "wc_compare", CMP_MAX = 4;
function cmpGet() { try { return JSON.parse(localStorage.getItem(CMP_KEY) || "[]").slice(0, CMP_MAX) } catch (e) { return MEM } }
let MEM = [];
function cmpSet(ids) { MEM = ids.slice(0, CMP_MAX); try { localStorage.setItem(CMP_KEY, JSON.stringify(MEM)) } catch (e) {} document.dispatchEvent(new CustomEvent("compare-change")) }
const META_KEY = "wc_compare_meta";
function cmpMeta() { try { return JSON.parse(localStorage.getItem(META_KEY) || "{}") } catch (e) { return {} } }
function cmpToggle(id, w) {
 if (w) { const m = cmpMeta(); m[id] = {id, brand: w.brand, name: w.name, image: w.image, image_url: w.image_url}; for (const k of Object.keys(m)) if (k !== id && !cmpGet().includes(k)) delete m[k]; try { localStorage.setItem(META_KEY, JSON.stringify(m)) } catch (e) {} }
 const ids = cmpGet();
 if (ids.includes(id)) { cmpSet(ids.filter(x => x !== id)); return true }
 if (ids.length >= CMP_MAX) { toast("You can compare up to 4 watches. Remove one first."); return false }
 cmpSet([...ids, id]); return true;
}
const compareURL = ids => "/compare?ids=" + ids.map(encodeURIComponent).join(",");
function mountTray(watches) {
 const byId = indexById(watches);
 let tray = document.getElementById("cmpTray");
 if (!tray) { tray = document.createElement("div"); tray.id = "cmpTray"; tray.setAttribute("role", "region"); tray.setAttribute("aria-label", "Compare list"); document.body.appendChild(tray) }
 const draw = () => {
  const meta = cmpMeta();
  const ws = cmpGet().map(id => byId.get(id) || meta[id]).filter(Boolean);
  tray.hidden = !ws.length;
  tray.innerHTML = `<div class="tin">${ws.map(w => `<div class="tw"><div class="tpic">${w.image || w.image_url ? `<img src="${esc(w.image ? "/" + w.image.replace(/^\//, "") : w.image_url)}" alt="">` : `<img src="/favicon.svg" alt="">`}</div><span>${esc(w.brand)}<br><b>${esc(w.name)}</b></span><button type="button" class="tx" data-id="${esc(w.id)}" aria-label="Remove ${esc(w.name)} from compare">×</button></div>`).join("")}
   ${Array.from({length: CMP_MAX - ws.length}, () => `<div class="tw empty">Add a watch</div>`).join("")}
   <div class="tact"><a class="tgo${ws.length < 2 ? " dis" : ""}" href="${compareURL(ws.map(w => w.id))}">Compare ${ws.length}</a><button type="button" class="tclr">Clear</button></div></div>`;
 };
 tray.onclick = e => {
  const x = e.target.closest(".tx"); if (x) { cmpToggle(x.dataset.id); return }
  if (e.target.closest(".tclr")) cmpSet([]);
  if (e.target.closest(".tgo.dis")) { e.preventDefault(); toast("Pick at least 2 watches to compare.") }
 };
 document.addEventListener("compare-change", draw);
 window.addEventListener("storage", e => { if (e.key === CMP_KEY) draw() });
 draw();
}
function toast(msg) {
 let t = document.getElementById("wcToast");
 if (!t) { t = document.createElement("div"); t.id = "wcToast"; t.setAttribute("role", "status"); document.body.appendChild(t) }
 t.textContent = msg; t.classList.add("on"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("on"), 3200);
}

// ---- the values to choose from in a correction ------------------------------------------------------------
// The words already used on the site, so a correction matches the filters. Attributes not listed (reference, price, weight...)
// have no list of possible values and are typed. FIXED ones allow nothing else (lib/server.js checks the same list).
const range = (a, b, step) => Array.from({length: Math.round((b - a) / step) + 1}, (_, i) => +(a + i * step).toFixed(2));
const FIXED_CHOICES = ["gender", "kind", "display"];
const CHOICES = {
 gender: ["Men's", "Women's", "Unisex"], kind: ["Wristwatch", "Pocket watch"], display: ["Analog", "Digital", "Analog-digital"],
 size: range(20, 60, .5), case_width: range(10, 60, .5), case_length: range(15, 65, .5), l2l: range(20, 65, .5), thick: range(4, 22, .1),
 lug: [...range(6, 12, 1), ...range(12.5, 26, .5), 27, 27.5, 28, 29, 30, 32], wr: [10, 15, 20, 30, 40, 45, 50, 60, 70, 75, 80, 90, 100, 101, 110, 120, 130, 150, 165, 180, 200, 203, 240, 250, 300, 310, 320, 330, 350, 400, 500, 550, 600, 750, 1000, 1200, 1250, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 10000],
 shape: ["Round", "Cushion", "Hexagonal", "Octagonal", "Oval", "Rectangular", "Square", "Tonneau", "Pentagonal", "Decagonal", "Dodecagonal", "Triangular", "Asymmetric"],
 mat: ["Stainless steel", "Titanium", "Bronze", "Brass", "Copper", "Aluminium", "Alloy", "Ceramic", "Carbon", "Sapphire", "Wood", "Resin", "Acetate", "Stone", "Concrete", "Gold", "Silver", "Platinum", "Palladium", "Tantalum", "Tungsten", "Zirconium", "Damascus steel"], caseback: ["Exhibition", "Solid", "Hinged cover"],
 bezel: ["Fixed", "Fixed (smooth)", "Fixed (fluted)", "Fixed (gem-set)", "Unidirectional rotating", "Bidirectional rotating", "Bidirectional 24h", "Internal rotating", "24h (GMT)", "12h", "Tachymeter", "Compass", "Countdown", "Slide rule", "Telemeter", "Pulsometer", "Decimal"],
 crystal: ["Sapphire", "Mineral", "Mineral (K1)", "Hardlex (mineral)", "Acrylic", "Sapphire-coated mineral", "No crystal"], crystal_shape: ["Flat", "Domed", "Double-domed", "Box", "Curved", "Faceted"],
 dial_color: ["Black", "White", "Blue", "Silver", "Green", "Gold", "Grey", "Red", "Cream", "Orange", "Brown", "Skeleton", "Yellow", "Pink", "Copper", "Teal", "Purple", "Champagne", "Salmon", "Multicolor"],
 dial_mat: ["Aluminium", "Aventurine", "Brass", "Bronze", "Carbon", "Ceramic", "Concrete", "Copper", "Diamond", "Enamel", "Fabric", "Glass", "Gold", "Lacquer", "Leather", "Meteorite", "Mother-of-pearl", "Paper", "Porcelain", "Resin", "Sapphire", "Silver", "Steel", "Stone", "Super-LumiNova", "Titanium", "Wood"],
 markers: ["Applied indices", "Printed indices", "Baton indices", "Gem-set indices", "Arabic numerals", "Roman numerals", "Breguet numerals", "California dial", "Dot markers", "Eastern Arabic numerals", "No markers"],
 date_fn: ["No date", "Date", "Day-date", "Big date", "Pointer date"], mov: ["Automatic", "Manual", "Quartz", "Meca-quartz", "Solar", "Kinetic", "Spring Drive", "Tuning fork"],
 mov_model: ["ETA 2671", "ETA 2824", "ETA 2824-2", "ETA 2834-2", "ETA 2836-2", "ETA 2892", "ETA 2892-A2", "ETA 2893-2", "ETA 6497-1", "ETA 6498-1", "ETA 7001", "ETA 7750", "La Joux-Perret G100", "La Joux-Perret G101", "Landeron 24", "Miyota 2025", "Miyota 2035", "Miyota 2036", "Miyota 2115", "Miyota 2305", "Miyota 2315", "Miyota 2415", "Miyota 8205", "Miyota 8215", "Miyota 8217", "Miyota 82S0", "Miyota 82S5", "Miyota 82S7", "Miyota 8315", "Miyota 9015", "Miyota 9039", "Miyota 9075", "Miyota 90S5", "Miyota 9100", "Miyota 9122", "Miyota 9132", "Miyota 9133", "PT5000", "Ronda 1062", "Ronda 1069", "Ronda 3540.D", "Ronda 5030.D", "Ronda 505", "Ronda 505.24", "Ronda 515", "Ronda 515.24H", "Ronda 517", "Ronda 585", "Ronda 6004.B", "Ronda 6004.D", "Ronda 704", "Ronda 705", "Ronda 708", "Ronda 715", "Ronda 751", "Ronda 762", "Ronda 763", "Ronda 775", "Seagull ST1901", "Seiko 4R34", "Seiko 4R35", "Seiko 4R36", "Seiko 6R55", "Seiko NH34", "Seiko NH35", "Seiko NH36", "Seiko NH38", "Seiko NH70", "Seiko VH31", "Seiko VK61", "Seiko VK63", "Seiko VK64", "Seiko VK67", "Seiko VK68", "Sellita SW200-1", "Sellita SW200-2", "Sellita SW210-1", "Sellita SW216-1", "Sellita SW240-1", "Sellita SW261-1", "Sellita SW266-1", "Sellita SW300-1", "Sellita SW330-2", "Sellita SW360-1", "Sellita SW500", "Sellita SW510", "Soprod A10", "Soprod C125", "Soprod M100", "Soprod P024"],
 mov_maker: ["Breguet", "Citizen", "Concepto", "Dubois Dépraz", "Epson", "ETA", "ETA (Unitas)", "ETA (Valjoux)", "Hangzhou", "In-house", "Kenissi", "La Joux-Perret", "Landeron", "Longines", "Miyota (Citizen)", "Omega", "Orient", "Peacock", "Piaget", "Rolex", "Ronda", "Seagull", "Seiko (TMI)", "Sellita", "Shanghai", "Soprod", "STP", "Swiss Tech", "Tianjin", "Vaucher", "Vostok", "Zenith"],
 freq: [14400, 18000, 18800, 19728, 21000, 21400, 21600, 25200, 28000, 28800, 32768, 36000, 262144], pr: range(24, 240, 1), battery: [2, 2.1, 3, 3.3, 3.5, 3.8, 4, 4.5, 5, 6, 7, 8, 10, 11],
 jewels: range(1, 70, 1), lift: range(38, 58, 1),
 accuracy: ["-4/+6 s/day", "-10/+20 s/day", "-10/+30 s/day", "-20/+40 s/day", "-35/+45 s/day", "±5 s/day", "±7 s/day", "±10 s/day", "±12 s/day", "±15 s/day", "±20 s/day", "-10/+20 s/month", "±15 s/month", "±20 s/month", "±10 s/year", "±1 s/day", "±2 s/day", "±3 s/day", "±4 s/day", "±6 s/day", "±8 s/day", "±25 s/day", "±30 s/day", "-1/+6 s/day", "-2/+8 s/day", "-3/+7 s/day", "-5/+10 s/day", "-5/+15 s/day", "-5/+20 s/day", "-8/+15 s/day", "-10/+15 s/day", "-15/+25 s/day", "-15/+30 s/day", "-10/+15 s/month", "±10 s/month"],
 comps: ["Date", "Day", "Big date", "Pointer date", "Complete calendar", "Annual calendar", "Perpetual calendar", "Moonphase", "Chronograph", "Flyback", "GMT", "World time", "Small seconds", "Power reserve indicator", "Alarm", "Jumping hour", "Retrograde", "Regulator", "Tourbillon", "Minute repeater", "24-hour display", "Automaton", "Compass", "Countdown timer", "Day-night indicator", "Dead-beat seconds", "Equation of time", "Leap year", "Split-seconds chronograph", "Thermometer", "Tide", "Week number"],
 strap: ["Bracelet", "Mesh", "Leather", "Rubber", "Fabric", "NATO", "Chain", "Resin", "Wood"],
 country: ["Albania", "Argentina", "Armenia", "Australia", "Austria", "Bahrain", "Bangladesh", "Belarus", "Belgium", "Bosnia and Herzegovina", "Botswana", "Brazil", "Bulgaria", "Canada", "Chile", "China", "Colombia", "Costa Rica", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Ecuador", "Egypt", "Estonia", "Finland", "France", "Georgia", "Germany", "Ghana", "Greece", "Hong Kong", "Hungary", "Iceland", "India", "Indonesia", "Ireland", "Isle of Man", "Israel", "Italy", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kuwait", "Latvia", "Lebanon", "Liechtenstein", "Lithuania", "Luxembourg", "Macau", "Malaysia", "Malta", "Mexico", "Moldova", "Monaco", "Montenegro", "Morocco", "Nepal", "Netherlands", "New Zealand", "Nigeria", "North Macedonia", "Northern Ireland", "Norway", "Oman", "Pakistan", "Panama", "Peru", "Philippines", "Poland", "Portugal", "Qatar", "Romania", "Russia", "Rwanda", "San Marino", "Saudi Arabia", "Serbia", "Singapore", "Slovakia", "Slovenia", "South Africa", "South Korea", "Spain", "Sri Lanka", "Sweden", "Switzerland", "Taiwan", "Thailand", "Tunisia", "Turkey", "Ukraine", "United Arab Emirates", "United Kingdom", "United States", "Uruguay", "Venezuela", "Vietnam"],
};
/** Draws the right control for an attribute into el: a dropdown, tick boxes when several values can be right, or a text box.
 *  Whatever is chosen is kept as text in <input name="value">, which is returned. now: the watch's present value. */
function valueControl(el, k, now) {
 const f = BY_KEY[k], list = f.type === "bool" ? ["Yes", "No"] : CHOICES[k], fixed = f.type === "bool" || FIXED_CHOICES.includes(k), unit = f.unit && f.unit !== "$" ? " " + f.unit : "";
 const typed = `<input class="vt" autocomplete="off" aria-label="Type the value" inputmode="${f.type === "num" ? "decimal" : "text"}" placeholder="${f.type === "num" ? "Type a number" + (unit ? " in" + unit : "") : "Type the value"}"`;
 const have = Array.isArray(now) ? now : [];
 el.innerHTML = '<input type="hidden" name="value">' + (!list ? typed + ">"
  : f.type === "list" ? `<div class="vl" role="group" aria-label="Choose every one that applies">${[...new Set([...list, ...have])].map(x => `<label class="rad"><input type="checkbox" value="${esc(x)}"${have.includes(x) ? " checked" : ""}> ${esc(x)}</label>`).join("")}</div>${typed.replace("Type the value\"", "Something else (optional)\"").replace(/placeholder="[^"]*"/, 'placeholder="Something else? Type it here"')}>`
  : `<select class="vs1" aria-label="Corrected value"><option value="">Choose…</option>${fixed ? "" : '<option value="*">Not in the list? Type it here…</option>'}${list.map(x => `<option value="${esc(x)}">${esc(x + unit)}</option>`).join("")}</select>${fixed ? "" : typed + " hidden>"}`);
 const out = el.querySelector("[name=value]"), sel = el.querySelector("select"), box = el.querySelector(".vt");
 const put = () => {
  if (sel) { const other = sel.value === "*"; if (box) box.hidden = !other; out.value = other ? box.value.trim() : sel.value }
  else out.value = [...[...el.querySelectorAll("[type=checkbox]:checked")].map(x => x.value), box.value.trim()].filter(Boolean).join(", ");
 };
 el.oninput = el.onchange = put; put();
 if (sel && box) sel.addEventListener("change", () => { if (sel.value === "*") box.focus() });
 return out;
}

// ---- suggest a correction -------------------------------------------------------------------------------
function openCorrection(w, field) {
 const dlg = document.createElement("dialog");
 dlg.className = "corr";
 const opts = FIELDS.map(f => `<option value="${f.k}"${f.k === field ? " selected" : ""}>${esc(f.group + " · " + f.label)}</option>`).join("");
 dlg.innerHTML = `<form method="dialog" class="cf" novalidate>
  <h2>Suggest a Correction</h2><p class="cw">${esc(w.brand)} ${esc(w.name)}</p>
  <label>Attribute<select name="field" required>${opts}</select></label>
  <p class="cur">Currently listed: <b id="cfCur"></b></p>
  <fieldset><legend>The Correct Value Is…</legend>
   <label class="rad"><input type="radio" name="state" value="value" checked> A specific value</label>
   <label class="rad"><input type="radio" name="state" value="unknown"> Not published by the maker</label>
   <label class="rad"><input type="radio" name="state" value="na"> Not applicable to this watch</label></fieldset>
  <div id="cfValWrap"><span class="vh">Corrected value <span id="cfUnit"></span></span><div id="cfVal"></div></div>
  <label><span>Source URL <span class="req">(required)</span></span><input name="source_url" type="url" required placeholder="https://… maker's spec page, manual, review"></label>
  <label><span>Supporting document <span class="opt">(optional · PDF or image, up to 5 MB)</span></span><input name="file" type="file" accept="application/pdf,image/png,image/jpeg,image/webp"></label>
  <label><span>Notes <span class="opt">(optional)</span></span><textarea name="notes" rows="2" maxlength="1000"></textarea></label>
  <label><span>Your email <span class="opt">(optional, only used if we have a question)</span></span><input name="email" type="email" autocomplete="email"></label>
  <input name="website" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
  <div id="cfTs"></div>
  <p class="cerr" id="cfErr" role="alert"></p>
  <div class="cbtn"><button type="button" value="cancel" class="sec">Cancel</button><button type="submit" class="pri">Submit for review</button></div>
 </form>`;
 document.body.appendChild(dlg);
 const form = dlg.querySelector("form"), $ = s => form.querySelector(s);
 let shown;
 const sync = () => {
  const f = BY_KEY[form.field.value], st = form.state.value;
  $("#cfCur").innerHTML = cell(w, f.k);
  $("#cfValWrap").hidden = st !== "value";
  $("#cfUnit").textContent = f.type === "list" ? "(tick every one that applies)" : f.unit && f.unit !== "$" ? "(" + f.unit + ")" : "";
  if (shown !== f.k) { shown = f.k; valueControl($("#cfVal"), f.k, state(w, f.k) === "value" ? w[f.k] : null) }
 };
 form.addEventListener("change", sync); sync();
 loadTurnstile($("#cfTs"));
 form.querySelector("button.sec").onclick = () => dlg.close();
 dlg.addEventListener("close", () => dlg.remove());
 form.onsubmit = async e => {
  e.preventDefault();
  const err = $("#cfErr"); err.textContent = "";
  const f = BY_KEY[form.field.value];
  if (form.state.value === "value") {
   const v = form.value.value.trim();
   if (!v) { err.textContent = "Choose the corrected value."; return }
   if (f.type === "num" && !/^\d+(?:[.,]\d+)?$/.test(v)) { err.textContent = "Enter a number" + (f.unit ? " in " + f.unit : "") + ", e.g. 11.2"; return }
   if (f.type === "bool" && !/^(y|yes|n|no|true|false)$/i.test(v)) { err.textContent = "Enter yes or no."; return }
  }
  if (!/^https?:\/\/\S+\.\S+/.test(form.source_url.value.trim())) { err.textContent = "Add a link to where the correct value is published."; return }
  const file = form.file.files[0];
  if (file && file.size > 5 * 1024 * 1024) { err.textContent = "That file is over 5 MB."; return }
  const fd = new FormData(form);
  fd.set("watch_id", w.id); fd.set("watch_url", w.url || ""); fd.set("brand", w.brand || ""); fd.set("watch_name", w.name || "");
  fd.set("current", state(w, f.k) === "value" ? JSON.stringify(w[f.k]) : state(w, f.k));
  if (!file) fd.delete("file");
  const btn = form.querySelector(".pri"); btn.disabled = true; btn.textContent = "Sending…";
  try {
   const r = await fetch("/api/corrections", {method: "POST", body: fd});
   const j = await r.json().catch(() => ({}));
   if (!r.ok) throw new Error(j.error || "The server said " + r.status);
   form.innerHTML = `<h2>Thank You</h2><p>Your correction for <b>${esc(f.label)}</b> is in the review queue. Once it's checked against your source, the change goes live for everyone.</p><div class="cbtn"><button type="button" class="pri" id="cfOk">Done</button></div>`;
   form.querySelector("#cfOk").onclick = () => dlg.close();
  } catch (x) { err.textContent = "Could not send: " + x.message; btn.disabled = false; btn.textContent = "Submit for review" }
 };
 dlg.showModal();
}
let TS_KEY;
async function loadTurnstile(el) {
 try {
  if (TS_KEY === undefined) TS_KEY = (await (await fetch("/api/config")).json()).turnstileSiteKey || null;
 } catch (e) { TS_KEY = null }
 if (!TS_KEY) return;
 const go = () => window.turnstile.render(el, {sitekey: TS_KEY, "response-field-name": "cf-turnstile-response"});
 if (window.turnstile) return go();
 const s = document.createElement("script"); s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js"; s.async = true; s.onload = go; document.head.appendChild(s);
}

// ---- shared styles ---------------------------------------------------------------------------------------
const css = `
.st-na{display:inline-block;font:600 11px system-ui,sans-serif;letter-spacing:.4px;color:var(--mut);border:1px dashed var(--line);border-radius:4px;padding:0 5px}
.st-unk{font:italic 12px system-ui,sans-serif;color:var(--mut);opacity:.75}
.srcm{font:600 9px system-ui,sans-serif;color:var(--acc);margin-left:2px;cursor:help}
#cmpTray{position:fixed;left:0;right:0;bottom:0;z-index:20;background:var(--card);border-top:1px solid var(--line);box-shadow:0 -4px 18px rgba(0,0,0,.08);padding:10px 12px calc(10px + env(safe-area-inset-bottom,0px));font:12px system-ui,sans-serif}
#cmpTray[hidden]{display:none}
#cmpTray .tin{max-width:1100px;margin:auto;display:flex;gap:8px;align-items:stretch;overflow-x:auto}
#cmpTray .tw{position:relative;flex:1 0 150px;max-width:230px;display:flex;gap:8px;align-items:center;border:1px solid var(--line);border-radius:10px;padding:6px 26px 6px 6px;background:var(--bg);line-height:1.25;color:var(--mut)}
#cmpTray .tw b{color:var(--ink);font-weight:600;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
#cmpTray .tw.empty{justify-content:center;border-style:dashed;padding:6px}
#cmpTray .tpic{flex:0 0 40px;height:40px;background:var(--chip);border-radius:6px;display:flex;align-items:center;justify-content:center;overflow:hidden}
#cmpTray .tpic img{max-width:100%;max-height:100%;object-fit:contain}
#cmpTray .tx{position:absolute;top:3px;right:3px;width:22px;height:22px;margin:0;padding:0;border:0;background:none;color:var(--mut);font-size:16px;line-height:1;cursor:pointer}
#cmpTray .tact{display:flex;flex-direction:column;gap:6px;justify-content:center;flex:0 0 auto}
#cmpTray .tgo{background:var(--acc);color:#fff;text-decoration:none;font-weight:600;border-radius:8px;padding:8px 14px;text-align:center;white-space:nowrap}
#cmpTray .tgo.dis{opacity:.45}
#cmpTray .tclr{width:auto;margin:0;padding:4px 10px;font-size:12px}
body.has-tray{padding-bottom:84px}
.cmpb{font:12px system-ui,sans-serif;width:auto;margin:0;padding:4px 10px;border-radius:20px;background:transparent;border:1px solid var(--line);color:var(--ink)}
.cmpb[aria-pressed="true"]{background:var(--acc);border-color:var(--acc);color:#fff}
#wcToast{position:fixed;left:50%;bottom:110px;transform:translateX(-50%) translateY(20px);opacity:0;transition:.2s;background:var(--ink);color:var(--bg);padding:9px 14px;border-radius:8px;font:13px system-ui,sans-serif;z-index:40;pointer-events:none}
#wcToast.on{opacity:1;transform:translateX(-50%)}
dialog.corr{border:1px solid var(--line);border-radius:14px;background:var(--card);color:var(--ink);padding:0;width:min(520px,94vw);max-height:92vh}
dialog.corr::backdrop{background:rgba(0,0,0,.45)}
.cf{display:flex;flex-direction:column;gap:12px;padding:20px;font:14px system-ui,sans-serif}
.cf h2{margin:0;font:600 20px Georgia,serif}.cf .cw{margin:-6px 0 0;color:var(--mut)}
.cf label{display:flex;flex-direction:column;gap:4px;font-weight:600;font-size:13px}
.cf label.rad{flex-direction:row;align-items:center;gap:8px;font-weight:400}
.cf #cfValWrap{display:flex;flex-direction:column;gap:4px}.cf .vh{font-weight:600;font-size:13px}.cf #cfVal{display:flex;flex-direction:column;gap:6px}
.cf .vl{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:4px 10px;max-height:190px;overflow:auto;border:1px solid var(--line);border-radius:8px;padding:8px 10px}
.cf input:not([type=radio]):not([type=checkbox]),.cf select,.cf textarea{font:inherit;font-weight:400;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink)}
.cf fieldset{border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:0;display:flex;flex-direction:column;gap:4px}
.cf legend{font-weight:600;font-size:13px;padding:0 4px}
.cf .cur{margin:-4px 0 0;color:var(--mut);font-size:13px}.cf .cur b{color:var(--ink);font-weight:500}
.cf .opt,.cf .req,#cfUnit{font-weight:400;color:var(--mut)}
.cf .hp{position:absolute;left:-9999px;width:1px;height:1px}
.cf .cerr{color:var(--bad,#a8402a);margin:0;min-height:1em;font-size:13px}
.cf .cbtn{display:flex;gap:8px;justify-content:flex-end}
.cf .cbtn button{width:auto;margin:0;padding:9px 16px;border-radius:8px;font:600 14px system-ui,sans-serif;cursor:pointer}
.cf .pri{background:var(--acc);border:1px solid var(--acc);color:#fff}.cf .sec{background:transparent;border:1px solid var(--line);color:var(--ink)}
.cf [hidden]{display:none}
.car{position:relative}
.carlink{display:flex;align-items:center;justify-content:center;width:100%;height:100%;cursor:pointer;text-decoration:none}
.carbtn{position:absolute;top:50%;transform:translateY(-50%);width:38px;height:38px;margin:0;padding:0;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--ink);font:26px/1 system-ui,sans-serif;cursor:pointer;display:flex;align-items:center;justify-content:center;z-index:2;opacity:.92}
.carbtn[hidden],.cardots[hidden]{display:none}
.carbtn.prev{left:8px}.carbtn.next{right:8px}.carbtn:hover,.carbtn:focus-visible{border-color:var(--acc);opacity:1}
.cardots{position:absolute;left:0;right:0;bottom:10px;display:flex;gap:6px;justify-content:center;z-index:2}
.cardots button{width:8px;height:8px;min-width:0;padding:0;margin:0;border-radius:4px;border:0;background:var(--line);cursor:pointer}
.cardots button.on{background:var(--acc);width:18px}
.carcount{font:12px system-ui,sans-serif;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:10px;padding:1px 9px}
.car .carlink img{transition:opacity .15s}
`;
const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
document.addEventListener("compare-change", () => document.body.classList.toggle("has-tray", cmpGet().length > 0));
document.addEventListener("DOMContentLoaded", () => document.body.classList.toggle("has-tray", cmpGet().length > 0));

/* Prices: one amount, or "low – high" when the variants are priced differently. */
function money(w, v) {
 const f = w.currency && w.currency !== "USD";
 return (f ? w.currency + " " : "$") + Number(v).toLocaleString() + (f && w.fx ? " ($" + Math.round(v * w.fx).toLocaleString() + ")" : "");
}
function priceText(w) {
 const ps = (w.variants || []).map(v => Number(v.price)).filter(p => p > 0);
 if (!ps.length) return w.price == null ? "" : money(w, w.price);
 const lo = Math.min(...ps), hi = Math.max(...ps);
 if (lo === hi) return money(w, lo);
 const f = w.currency && w.currency !== "USD", p = f ? w.currency + " " : "$";
 return p + lo.toLocaleString() + " – " + (f ? "" : "$") + hi.toLocaleString() + (f && w.fx ? " ($" + Math.round(lo * w.fx).toLocaleString() + " – $" + Math.round(hi * w.fx).toLocaleString() + ")" : "");
}
/** The finder's "More specs" filters, shared with advanced.html. kind: multi (pick values), bool (is true),
 *  has (any confirmed value, e.g. a limited edition), band (number ranges: [from, below, label]). */
const BANDS_PR = [[0,40,"Under 40 h"],[40,60,"40–59 h"],[60,80,"60–79 h"],[80,100,"80–99 h"],[100,Infinity,"100 h and up"]];
const BANDS_WT = [[0,80,"Under 80 g"],[80,100,"80–99 g"],[100,120,"100–119 g"],[120,150,"120–149 g"],[150,Infinity,"150 g and up"]];
const XF = [
 {k:"availability",kind:"multi",label:"Availability",top:1},
 {k:"gender",kind:"multi",label:"Men's / Women's",top:1},{k:"kind",kind:"multi",label:"Watch type",top:1},
 {k:"dial_color",kind:"multi"},{k:"mov_maker",kind:"multi"},{k:"crystal",kind:"multi"},{k:"caseback",kind:"multi"},
 {k:"screw_crown",kind:"bool",label:"Screw-down crown"},{k:"caseback_screw",kind:"bool",label:"Screw-down caseback"},
 {k:"bezel",kind:"multi"},{k:"date_fn",kind:"multi"},{k:"pr",kind:"band",label:"Power reserve",bands:BANDS_PR},
 {k:"freq",kind:"multi",label:"Frequency",fmt:v=>Number(v).toLocaleString()+" bph"},
 {k:"hand_wind",kind:"bool",label:"Can be hand-wound"},{k:"hacking",kind:"bool",label:"Hacking seconds"},{k:"strap",kind:"multi"},{k:"micro_adj",kind:"bool",label:"Micro-adjustable clasp"},
 {k:"weight",kind:"band",label:"Total weight",bands:BANDS_WT},
 {k:"shape",kind:"multi"},{k:"dial_mat",kind:"multi"},{k:"markers",kind:"multi"},{k:"crystal_shape",kind:"multi"},
 {k:"limited",kind:"has",label:"Limited edition"},{k:"engraving_choices",kind:"has",label:"Engraving choices"},
 {k:"battery",kind:"band",label:"Battery life",bands:[[0,2,"Under 2 years"],[2,5,"2–4 years"],[5,10,"5–9 years"],[10,Infinity,"10 years and up"]]},
 {k:"jewels",kind:"band",label:"Jewels",bands:[[0,21,"Under 21 jewels"],[21,25,"21–24 jewels"],[25,30,"25–29 jewels"],[30,Infinity,"30 jewels and up"]]},
 {k:"mov_h",kind:"band",label:"Movement height",bands:[[0,4,"Under 4 mm"],[4,5,"4–4.9 mm"],[5,6,"5–5.9 mm"],[6,Infinity,"6 mm and up"]]},
 {k:"lift",kind:"multi",label:"Lift angle",fmt:v=>v+"°"},{k:"accuracy",kind:"multi",label:"Rated accuracy"}];
const soldOutBadge = w => w.sold_out ? ' <span class="soldout">Sold out</span>' : "";

window.WC = {XF, OPTIONAL, money, priceText, soldOutBadge, WR_BANDS, calKey, carousel, filterLink, brandUrl, vview, vindex, indexById, FIELDS, BY_KEY, esc, state, fmt, cell, cmpKey, loadWatches, applyOverrides, corrected, correctedBadge, cmpGet, cmpSet, cmpToggle, compareURL, mountTray, openCorrection, valueControl, CHOICES, toast, CMP_MAX, attribution};
})();
