// Finding the picture behind a link the admin pasted (functions/api/admin/pictures.js). Pure functions + an injectable fetch,
// so tests_js/pictures.test.mjs can run them without a network.

const UA = "Mozilla/5.0 (compatible; WatchChooserBot/1.0; +https://watchchooser.com)";
const MAX_HTML = 1500000;
const IMG_EXT = /\.(?:jpe?g|png|webp|gif|avif)(?:[?#].*)?$/i;

/** A clean https URL, or throws. http links are upgraded (the site is https; a plain-http picture would be blocked). */
export function cleanUrl(raw) {
  let u;
  try { u = new URL(String(raw || "").trim()) } catch { throw new Error("That isn't a web address") }
  if (!/^https?:$/.test(u.protocol)) throw new Error("Use a web address that starts with https://");
  const h = u.hostname.toLowerCase();
  if (!h.includes(".") || /^(?:localhost|127\.|10\.|192\.168\.|169\.254\.|0\.)/.test(h) || /\.(?:local|internal)$/.test(h)) throw new Error("That address can't be used");
  u.protocol = "https:";
  u.hash = "";
  return u.toString();
}

const attr = (tag, name) => { const m = new RegExp(`${name}\\s*=\\s*("([^"]*)"|'([^']*)'|([^\\s>]+))`, "i").exec(tag); return m ? (m[2] ?? m[3] ?? m[4] ?? "").replace(/&amp;/g, "&").trim() : "" };

/** Candidate pictures on an HTML page, best first: [{url, kind}] (urls made absolute against `base`). */
export function candidatesFromHtml(html, base) {
  const out = [], seen = new Set();
  const add = (src, kind) => {
    if (!src || /^data:/i.test(src)) return;
    let u; try { u = new URL(src.replace(/&amp;/g, "&"), base) } catch { return }
    if (!/^https?:$/.test(u.protocol)) return;
    u.protocol = "https:"; u.hash = "";
    const s = u.toString();
    if (seen.has(s) || /sprite|favicon|logo|icon|placeholder|pixel|spacer|\.svg(?:[?#]|$)/i.test(s)) return;
    seen.add(s); out.push({ url: s, kind });
  };
  const metas = html.match(/<meta\b[^>]*>/gi) || [];
  for (const t of metas) {
    const key = (attr(t, "property") || attr(t, "name")).toLowerCase();
    if (/^(?:og:image(?::secure_url|:url)?|twitter:image(?::src)?)$/.test(key)) add(attr(t, "content"), "page picture");
  }
  for (const t of html.match(/<link\b[^>]*>/gi) || []) if (/image_src/i.test(attr(t, "rel"))) add(attr(t, "href"), "page picture");
  for (const m of html.matchAll(/<script\b[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script>/gi)) {
    try {
      const walk = x => {
        if (!x) return;
        if (Array.isArray(x)) return x.forEach(walk);
        if (typeof x === "object") {
          if (x.image) for (const i of [].concat(x.image)) add(typeof i === "string" ? i : i && (i.url || i.contentUrl), "product data");
          for (const v of Object.values(x)) if (v && typeof v === "object") walk(v);
        }
      };
      walk(JSON.parse(m[1]));
    } catch { /* ignore broken JSON-LD */ }
  }
  let n = 0;
  for (const t of html.match(/<img\b[^>]*>/gi) || []) {
    if (n >= 12) break;
    const src = attr(t, "data-src") || attr(t, "data-lazy-src") || attr(t, "src") || (attr(t, "srcset").split(",")[0] || "").trim().split(/\s+/)[0];
    const w = +attr(t, "width") || 0;
    if (w && w < 150) continue;
    if (src) { add(src, "picture on the page"); n++; }
  }
  return out.slice(0, 10);
}

/** Does this URL answer with a real picture? Returns {ok, type, bytes}. */
export async function probe(url, f = fetch) {
  try {
    const r = await f(url, { headers: { "user-agent": UA, accept: "image/*,*/*;q=0.5", range: "bytes=0-2047" }, redirect: "follow" });
    const type = (r.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
    const total = +((/\/(\d+)$/.exec(r.headers.get("content-range") || "") || [])[1] || r.headers.get("content-length") || 0);
    try { await r.body?.cancel() } catch { /* ignore */ }
    if (!(r.status === 200 || r.status === 206)) return { ok: false, type, bytes: total, status: r.status };
    if (!type.startsWith("image/") || type.includes("svg")) return { ok: false, type, bytes: total };
    if (total && total < 3000) return { ok: false, type, bytes: total, tiny: true };
    return { ok: true, type, bytes: total };
  } catch (e) { return { ok: false, error: String(e.message || e) } }
}

/** The pictures behind a pasted link: the link itself when it is a picture, else the best pictures on the page.
 *  Returns {page, candidates: [{url, kind}]}; throws Error(message) when nothing usable was found. */
export async function findPictures(raw, f = fetch) {
  const url = cleanUrl(raw);
  if (IMG_EXT.test(url)) {
    const p = await probe(url, f);
    if (p.ok) return { page: null, candidates: [{ url, kind: "your link" }] };
  }
  let r;
  try { r = await f(url, { headers: { "user-agent": UA, accept: "text/html,image/*;q=0.8,*/*;q=0.5" }, redirect: "follow" }) }
  catch (e) { throw new Error("Couldn't open that page: " + (e.message || e)) }
  const type = (r.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
  if (type.startsWith("image/") && !type.includes("svg")) {
    try { await r.body?.cancel() } catch { /* ignore */ }
    return { page: null, candidates: [{ url: r.url || url, kind: "your link" }] };
  }
  if (!r.ok) throw new Error(`That page answered ${r.status}. Some shops block automated readers: open the picture in your browser, copy the picture's own address, and paste that instead.`);
  if (!/html|xml/.test(type)) throw new Error("That link isn't a page or a picture");
  const text = (await r.text()).slice(0, MAX_HTML);
  const base = r.url || url;
  const found = candidatesFromHtml(text, base);
  const good = [];
  for (const c of found) {
    if (good.length >= 6) break;
    const p = await probe(c.url, f);
    if (p.ok) good.push(c);
  }
  if (!good.length) throw new Error("No usable picture found on that page. Open the picture itself, copy its address and paste that.");
  const title = (/<title[^>]*>([\s\S]*?)<\/title>/i.exec(text) || [])[1];
  return { page: { url: base, title: (title || "").replace(/\s+/g, " ").trim().slice(0, 160) }, candidates: good };
}
