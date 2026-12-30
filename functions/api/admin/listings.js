import { json } from "../../../lib/server.js";
// Suspect listings held back by the build (review.py) and the admin's decisions on them.
// GET: { held: [{reason, watch}], decisions: {<watch_id>: decision} }
// POST {id, decision: "published" | "removed" | "undo", brand?, name?, reason?}   (brand, name, reason: for a listing that wasn't held, e.g. from /admin/flags)
async function held(request, env) {
  const r = await env.ASSETS.fetch(new URL("/admin/review.json", request.url));
  return r.ok ? r.json() : [];
}
export async function onRequestGet({ request, env }) {
  const [list, { results }] = await Promise.all([held(request, env),
    env.DB.prepare("SELECT watch_id, decision, brand, name, reason, decided_at FROM listing_reviews ORDER BY decided_at DESC").all()]);
  return json({ held: list, decided: results });
}
export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch (e) { return json({ error: "Bad request" }, 400) }
  const ids = Array.isArray(b.ids) ? b.ids : [b.id];
  if (!ids.length || ids.some(i => typeof i !== "string" || !/^[0-9a-f]{6,40}$/.test(i))) return json({ error: "Bad id" }, 400);
  if (b.decision === "undo") {
    await env.DB.batch(ids.map(i => env.DB.prepare("DELETE FROM listing_reviews WHERE watch_id = ?").bind(i)));
    return json({ ok: true });
  }
  if (!["published", "removed"].includes(b.decision)) return json({ error: "Bad decision" }, 400);
  const byId = new Map((await held(request, env)).map(h => [h.watch.id, h]));
  const own = k => (ids.length === 1 && typeof b[k] === "string" && b[k] ? b[k].slice(0, 300) : null);
  const stmts = [];
  for (const i of ids) {
    const h = byId.get(i);
    if (b.decision === "published" && !h) return json({ error: `Listing ${i} is not in the review list any more` }, 404);
    stmts.push(env.DB.prepare(`INSERT INTO listing_reviews (watch_id, decision, record, brand, name, reason, decided_at)
      VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
      ON CONFLICT(watch_id) DO UPDATE SET decision = excluded.decision, record = excluded.record, brand = excluded.brand,
        name = excluded.name, reason = excluded.reason, decided_at = excluded.decided_at`)
      .bind(i, b.decision, b.decision === "published" ? JSON.stringify(h.watch) : null,
            h ? h.watch.brand : own("brand"), h ? h.watch.name : own("name"), h ? h.reason : own("reason")));
  }
  await env.DB.batch(stmts);
  return json({ ok: true, count: stmts.length });
}
