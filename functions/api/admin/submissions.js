import { json } from "../../../lib/server.js";
// GET /api/admin/submissions?status=pending|approved|rejected|all&limit=100
export async function onRequestGet({ request, env }) {
  const u = new URL(request.url);
  const status = u.searchParams.get("status") || "pending";
  const limit = Math.min(500, +u.searchParams.get("limit") || 200);
  const where = status === "all" ? "" : "WHERE status = ?";
  const stmt = env.DB.prepare(`SELECT * FROM submissions ${where} ORDER BY created_at ${status === "pending" ? "ASC" : "DESC"} LIMIT ${limit}`);
  const { results } = await (status === "all" ? stmt : stmt.bind(status)).all();
  const counts = Object.fromEntries((await env.DB.prepare("SELECT status, COUNT(*) AS n FROM submissions GROUP BY status").all()).results.map(r => [r.status, r.n]));
  for (const r of results) delete r.ip_hash;
  return json({ submissions: results, counts });
}
