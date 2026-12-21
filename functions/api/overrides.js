import { json } from "../../lib/server.js";
// Approved corrections, grouped by watch: { overrides: { <watch_id>: { <field>: {state, value} } } }
// plus the admin's decisions on held listings: listings: { published: [records], removed: [ids] }
// (published records show on the site straight away; the next build reads both lists and bakes them in).
export async function onRequestGet({ env }) {
  if (!env.DB) return json({ overrides: {}, listings: { published: [], removed: [] }, images: [] });
  const [{ results }, l, im, pub] = await Promise.all([
    env.DB.prepare("SELECT watch_id, field, state, value, base_value FROM overrides").all(),
    env.DB.prepare("SELECT watch_id, decision, record FROM listing_reviews").all().catch(() => ({ results: [] })),
    env.DB.prepare("SELECT watch_id, variant, url FROM image_links").all().catch(() => ({ results: [] })),
    env.DB.prepare("SELECT requested_at FROM pictures_publish WHERE id = 1").first().catch(() => null)]);   // pictures the admin added (/admin/pictures)
  const out = {};
  for (const r of results) (out[r.watch_id] ||= {})[r.field] = { state: r.state, value: r.value == null ? null : JSON.parse(r.value), ...(r.base_value == null ? {} : { base: JSON.parse(r.base_value) }) };
  const listings = { published: [], removed: [] };
  for (const r of l.results) {
    if (r.decision === "removed") listings.removed.push(r.watch_id);
    else if (r.record) { try { listings.published.push(JSON.parse(r.record)) } catch (e) {} }
  }
  return json({ overrides: out, count: results.length, listings, images: im.results.map(r => ({ id: r.watch_id, v: r.variant, url: r.url })), pictures_publish: pub ? pub.requested_at : "" }, 200, { "cache-control": "public, max-age=60" });
}
