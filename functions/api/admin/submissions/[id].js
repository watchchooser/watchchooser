import { FIELD_TYPES, parseValue, json } from "../../../../lib/server.js";
// POST /api/admin/submissions/:id  {action: "approve"|"reject"|"reopen", state?, value?, note?}
// Approving publishes the (optionally edited) value as an override; it shows on the site within a minute.
export async function onRequestPost({ request, env, params }) {
  const id = +params.id;
  const sub = await env.DB.prepare("SELECT * FROM submissions WHERE id = ?").bind(id).first();
  if (!sub) return json({ error: "No such submission" }, 404);
  let body; try { body = await request.json() } catch { return json({ error: "Expected JSON" }, 400) }
  const note = (body.note || "").toString().slice(0, 1000) || null;

  if (body.action === "reject") {
    await env.DB.prepare("UPDATE submissions SET status='rejected', reviewer_note=?, reviewed_at=datetime('now') WHERE id=?").bind(note, id).run();
    return json({ ok: true, status: "rejected" });
  }
  if (body.action === "reopen") {
    await env.DB.prepare("UPDATE submissions SET status='pending', reviewed_at=NULL WHERE id=?").bind(id).run();
    return json({ ok: true, status: "pending" });
  }
  if (body.action !== "approve") return json({ error: "Unknown action" }, 400);

  const state = body.state || sub.proposed_state;
  if (!["value", "unknown", "na"].includes(state) || !FIELD_TYPES[sub.field]) return json({ error: "Bad state" }, 400);
  let value = null;
  if (state === "value") {
    try { value = body.value !== undefined ? parseValue(sub.field, Array.isArray(body.value) ? body.value.join(", ") : body.value) : JSON.parse(sub.proposed_value) }
    catch (e) { return json({ error: e.message }, 400) }
  }
  const v = value == null ? null : JSON.stringify(value);
  await env.DB.batch([
    env.DB.prepare(`INSERT INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at)
                    VALUES (?,?,?,?,?,?,datetime('now'))
                    ON CONFLICT (watch_id, field) DO UPDATE SET state=excluded.state, value=excluded.value,
                      source_url=excluded.source_url, submission_id=excluded.submission_id, updated_at=excluded.updated_at`)
      .bind(sub.watch_id, sub.field, state, v, sub.source_url, id),
    env.DB.prepare("UPDATE submissions SET status='approved', final_state=?, final_value=?, reviewer_note=?, reviewed_at=datetime('now') WHERE id=?")
      .bind(state, v, note, id),
  ]);
  return json({ ok: true, status: "approved" });
}
