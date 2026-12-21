import { FIELD_TYPES, parseValue, json } from "../../../lib/server.js";
// POST {watch_id, field, value, source_url?}: publish a correction straight away (used by /admin/ai; same checks as an approved submission).
// GET: every published correction.  DELETE ?watch_id=..&field=..: undo one (the scraped value shows again).
export async function onRequestGet({ env }) {
  const { results } = await env.DB.prepare("SELECT * FROM overrides ORDER BY updated_at DESC").all();
  return json({ overrides: results });
}
export async function onRequestDelete({ request, env }) {
  const u = new URL(request.url);
  await env.DB.prepare("DELETE FROM overrides WHERE watch_id = ? AND field = ?").bind(u.searchParams.get("watch_id"), u.searchParams.get("field")).run();
  return json({ ok: true });
}
export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch { return json({ error: "Expected JSON" }, 400) }
  if (typeof b.watch_id !== "string" || !/^[0-9a-f]{6,40}$/.test(b.watch_id)) return json({ error: "Bad id" }, 400);
  if (!FIELD_TYPES[b.field]) return json({ error: "Unknown attribute" }, 400);
  let v; try { v = parseValue(b.field, Array.isArray(b.value) ? b.value.join(", ") : b.value) } catch (e) { return json({ error: e.message }, 400) }
  const src = /^https?:\/\//.test(b.source_url || "") ? String(b.source_url).slice(0, 500) : null;
  const base = b.base === undefined || b.base === null ? null : JSON.stringify(b.base);   // the scraped value being corrected
  await env.DB.prepare(`INSERT INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value)
                        VALUES (?,?,?,?,?,NULL,datetime('now'),?)
                        ON CONFLICT (watch_id, field) DO UPDATE SET state=excluded.state, value=excluded.value,
                          source_url=excluded.source_url, submission_id=NULL, updated_at=excluded.updated_at, base_value=excluded.base_value`)
    .bind(b.watch_id, b.field, "value", JSON.stringify(v), src, base).run();
  return json({ ok: true });
}
