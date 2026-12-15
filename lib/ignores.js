// Data-quality issues the admin chose to ignore forever (/admin -> Data quality -> "Ignore forever").
// One row per (watch, check): an ignored "size" issue on a watch stays hidden after every rebuild, whatever its wording.
export const CHECKS = new Set(["movement", "size", "label", "split", "variants", "template", "price", "coverage", "registry", "stale"]);

/** The stable key of an issue: the watch id (or "brand:<name>" for a brand-level issue) and the check. */
export function ignoreKey(i) {
  return `${i.id || "brand:" + (i.brand || "")}|${i.check}`;
}

/** Validate what the admin page sends. Returns [{key, watch_id, check, brand, name, detail}] or throws Error(message). */
export function cleanItems(raw) {
  const list = Array.isArray(raw) ? raw : [];
  if (!list.length) throw new Error("Nothing to ignore");
  if (list.length > 500) throw new Error("Too many at once");
  return list.map(i => {
    if (!i || typeof i !== "object" || !CHECKS.has(i.check)) throw new Error("Unknown check");
    const id = i.id == null || i.id === "" ? null : String(i.id);
    if (id !== null && !/^[0-9a-f]{6,40}$/.test(id)) throw new Error("Bad watch id");
    if (id === null && !i.brand) throw new Error("A brand-level issue needs a brand");
    const t = (v, n) => (v == null ? null : String(v).slice(0, n));
    return { key: ignoreKey({ id, brand: i.brand, check: i.check }), watch_id: id, check: i.check, brand: t(i.brand, 120), name: t(i.name, 300), detail: t(i.detail, 500) };
  });
}
