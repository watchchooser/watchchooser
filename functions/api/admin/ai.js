import { json } from "../../../lib/server.js";
// AI review proposals for /admin/ai (written by ai_review.py through the D1 REST API).
// GET  ?status=new|accepted|skipped|all &kind= &fix=1 &limit=: proposals, newest first, with their suggested action.
// POST {ids: [n], status: "accepted"|"skipped"|"new"}: record what the admin did with them.
// The action itself (publish a listing, fix a value, ignore a flag) is done by the existing endpoints; this only keeps the state.
const STATUS = ["new", "accepted", "skipped"];
export async function onRequestGet({ request, env }) {
  const u = new URL(request.url), status = u.searchParams.get("status") || "new", kind = u.searchParams.get("kind") || "";
  const limit = Math.min(1000, Math.max(1, parseInt(u.searchParams.get("limit") || "300", 10) || 300));
  const where = [], args = [];
  if (status !== "all") { if (!STATUS.includes(status)) return json({ error: "Bad status" }, 400); where.push("status = ?"); args.push(status) }
  if (kind) { where.push("kind = ?"); args.push(kind) }
  if (u.searchParams.get("fix") === "1") where.push("has_fix = 1");
  const sql = `SELECT id, kind, status, payload FROM ai_proposals ${where.length ? "WHERE " + where.join(" AND ") : ""} ORDER BY has_fix DESC, id DESC LIMIT ?`;
  const { results } = await env.DB.prepare(sql).bind(...args, limit).all();
  const counts = await env.DB.prepare("SELECT status, COUNT(*) n FROM ai_proposals GROUP BY status").all();
  return json({ proposals: results.map(r => { let p = {}; try { p = JSON.parse(r.payload) } catch (e) {} return { ...p, _id: r.id, _status: r.status } }),
                counts: Object.fromEntries(counts.results.map(c => [c.status, c.n])) });
}
export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch { return json({ error: "Expected JSON" }, 400) }
  if (!STATUS.includes(b.status)) return json({ error: "Bad status" }, 400);
  const ids = (Array.isArray(b.ids) ? b.ids : []).filter(n => Number.isInteger(n)).slice(0, 500);
  if (!ids.length) return json({ error: "No ids" }, 400);
  await env.DB.prepare(`UPDATE ai_proposals SET status = ?, decided_at = CASE WHEN ? = 'new' THEN NULL ELSE datetime('now') END WHERE id IN (${ids.map(() => "?").join(",")})`)
    .bind(b.status, b.status, ...ids).run();
  return json({ ok: true, changed: ids.length });
}
