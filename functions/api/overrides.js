import { json } from "../../lib/server.js";
// Approved corrections, grouped by watch: { overrides: { <watch_id>: { <field>: {state, value} } } }
export async function onRequestGet({ env }) {
  if (!env.DB) return json({ overrides: {} });
  const { results } = await env.DB.prepare("SELECT watch_id, field, state, value FROM overrides").all();
  const out = {};
  for (const r of results) (out[r.watch_id] ||= {})[r.field] = { state: r.state, value: r.value == null ? null : JSON.parse(r.value) };
  return json({ overrides: out, count: results.length }, 200, { "cache-control": "public, max-age=60" });
}
