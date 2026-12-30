// Watches the admin flags while browsing the site (flag.js) and their queue (/admin/flags). Table watch_flags.
export const REASONS = { picture: "Wrong picture", spec: "Wrong spec", notwatch: "Not a watch", duplicate: "Duplicate", other: "Other" };
export const STATUS = ["open", "done", "dismissed"];
const text = (v, n) => { const s = v == null ? "" : String(v).replace(/\s+/g, " ").trim(); return s ? s.slice(0, n) : null };
const web = v => { const s = text(v, 1000); return s && /^https?:\/\//i.test(s) ? s : null };

/** A checked flag, or throws Error(message). */
export function cleanFlag(b) {
  b = b || {};
  if (!/^[0-9a-f]{6,40}$/.test(String(b.watch_id || ""))) throw new Error("Bad watch id");
  if (!Object.hasOwn(REASONS, b.reason)) throw new Error("Choose a reason");
  const path = text(b.path, 400);
  return {
    watch_id: b.watch_id, reason: b.reason, note: text(b.note, 500), brand: text(b.brand, 200), name: text(b.name, 300),
    path: path && /^\/(?![/\\])/.test(path) ? path : null,                    // a page of this site, never another site
    url: web(b.url), image: web(b.image) || (/^\/(?![/\\])/.test(b.image || "") ? text(b.image, 1000) : null),
  };
}
