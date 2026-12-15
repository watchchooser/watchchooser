import { json } from "../../../lib/server.js";
import { cleanItems } from "../../../lib/ignores.js";
// Data-quality issues the admin ignores forever (table quality_ignores).
// GET: { ignored: [{key, watch_id, check, brand, name, detail, ignored_at}] }
// POST {items: [{id, check, brand, name, detail}], action: "ignore" | "restore"}
export async function onRequestGet({ env }) {
  const { results } = await env.DB.prepare("SELECT key, watch_id, check_name AS \"check\", brand, name, detail, ignored_at FROM quality_ignores ORDER BY ignored_at DESC").all();
  return json({ ignored: results });
}
export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch (e) { return json({ error: "Bad request" }, 400) }
  if (!["ignore", "restore"].includes(b.action)) return json({ error: "Bad action" }, 400);
  let items; try { items = cleanItems(b.items) } catch (e) { return json({ error: e.message }, 400) }
  const stmts = items.map(i => b.action === "restore"
    ? env.DB.prepare("DELETE FROM quality_ignores WHERE key = ?").bind(i.key)
    : env.DB.prepare(`INSERT INTO quality_ignores (key, watch_id, check_name, brand, name, detail, ignored_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET brand = excluded.brand, name = excluded.name, detail = excluded.detail, ignored_at = excluded.ignored_at`)
      .bind(i.key, i.watch_id, i.check, i.brand, i.name, i.detail));
  await env.DB.batch(stmts);
  return json({ ok: true, count: stmts.length });
}
