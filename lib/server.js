// Shared by the Pages Functions in functions/. Kept outside functions/ so it isn't turned into a route.

// Attribute keys a correction may target, and how to validate the proposed value.
// Must stay in step with FIELDS in fields.js.
export const FIELD_TYPES = {
  size: "num", case_width: "num", case_length: "num", l2l: "num", thick: "num", thick_by_mov: "str", lug: "num", weight: "num", shape: "str", mat: "str", caseback: "str",
  caseback_screw: "bool", screw_crown: "bool", wr: "num", bezel: "str", crystal: "str", crystal_shape: "str",
  dial_color: "list", dial_mat: "str", markers: "list", date_fn: "str", mov: "str", mov_model: "str", mov_maker: "str",
  freq: "num", pr: "num", hand_wind: "bool", battery: "num", comps: "list", strap: "list", micro_adj: "bool",
  country: "str", price: "num", ref: "str", limited: "num",
  kind: "str", gender: "str", engraving_choices: "num", display: "str", hacking: "bool", jewels: "num", mov_h: "num", lift: "num", accuracy: "str",
};
// Attributes with a fixed set of values: the site filters on these exact words.
export const FIXED = { gender: ["Men's", "Women's", "Unisex"], kind: ["Wristwatch", "Pocket watch"], display: ["Analog", "Digital", "Analog-digital"] };

/** Parse a proposed value into the stored JSON type. Throws Error(message) on bad input. */
export function parseValue(field, raw) {
  const type = FIELD_TYPES[field];
  if (!type) throw new Error("Unknown attribute");
  const s = String(raw ?? "").trim();
  if (!s) throw new Error("Enter the corrected value");
  if (type === "num") {
    if (!/^\d+(?:[.,]\d+)?$/.test(s)) throw new Error("Enter a plain number");
    const v = Number(s.replace(",", "."));
    if (!(v > 0 && v < 1e6)) throw new Error("That number is out of range");
    return v;
  }
  if (type === "bool") {
    if (/^(y|yes|true)$/i.test(s)) return true;
    if (/^(n|no|false)$/i.test(s)) return false;
    throw new Error("Enter yes or no");
  }
  if (type === "list") {
    const items = [...new Set(s.split(",").map(x => x.trim()).filter(Boolean))];
    if (!items.length || items.length > 12 || items.some(x => x.length > 60)) throw new Error("List up to 12 short items, comma-separated");
    return items;
  }
  if (FIXED[field]) {
    const plain = x => x.toLowerCase().replace(/[^a-z]/g, ""), v = FIXED[field].find(x => plain(x) === plain(s));
    if (!v) throw new Error("Choose one of: " + FIXED[field].join(", "));
    return v;
  }
  if (s.length > 120) throw new Error("Keep the value under 120 characters");
  return s;
}

export const json = (body, status = 200, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers } });

export async function sha256(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
}

export function safeEqual(a, b) {
  a = String(a ?? ""); b = String(b ?? "");
  let diff = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) diff |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return diff === 0;
}

/** Is the request carrying the given Basic credentials? */
export function hasBasic(request, user, pass) {
  if (!user || !pass) return false;
  const h = request.headers.get("Authorization") || "";
  const [scheme, enc] = h.split(" ");
  if (scheme !== "Basic" || !enc) return false;
  let dec; try { dec = atob(enc) } catch { return false }
  const i = dec.indexOf(":");
  return i > 0 && safeEqual(dec.slice(0, i), user) && safeEqual(dec.slice(i + 1), pass);
}

/** Sniff the real file type; the browser-supplied type is not trusted. */
export function sniff(bytes) {
  const b = new Uint8Array(bytes.slice(0, 12));
  const str = String.fromCharCode(...b);
  if (str.startsWith("%PDF")) return "application/pdf";
  if (b[0] === 0x89 && str.slice(1, 4) === "PNG") return "image/png";
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return "image/jpeg";
  if (str.startsWith("RIFF") && str.slice(8, 12) === "WEBP") return "image/webp";
  return null;
}

export const isHttpUrl = s => { try { const u = new URL(s); return u.protocol === "https:" || u.protocol === "http:" } catch { return false } };
