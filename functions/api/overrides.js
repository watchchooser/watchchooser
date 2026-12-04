import { json } from "../../lib/server.js";
// Approved corrections, grouped by watch: { overrides: { <watch_id>: { <field>: {state, value} } } }
// plus the admin's decisions on held listings: listings: { published: [records], removed: [ids] }
// (published records show on the site straight away; the next build reads both lists and bakes them in).
export async function onRequestGet({ env }) {
  if (!env.DB) return json({ overrides: {}, listings: { published: [], removed: [] } });
  const [{ results }, l] = await Promise.all([
    env.DB.prepare("SELECT watch_id, field, state, value FROM overrides").all(),
    env.DB.prepare("SELECT watch_id, decision, record FROM listing_reviews").all().catch(() => ({ results: [] }))]);
  const out = {};
  for (const r of results) (out[r.watch_id] ||= {})[r.field] = { state: r.state, value: r.value == null ? null : JSON.parse(r.value) };
  const listings = { published: [], removed: [] };
  for (const r of l.results) {
    if (r.decision === "removed") listings.removed.push(r.watch_id);
    else if (r.record) { try { listings.published.push(JSON.parse(r.record)) } catch (e) {} }
  }
  return json({ overrides: out, count: results.length, listings }, 200, { "cache-control": "public, max-age=60" });
}
