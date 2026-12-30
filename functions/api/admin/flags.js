import { json } from "../../../lib/server.js";
import { cleanFlag, STATUS } from "../../../lib/flags.js";
// "Flagged by me": watches the admin flagged while browsing the site. Admin login only (functions/_middleware.js).
// GET  ?status=open|done|dismissed    newest first, with the number in each status
// POST {action: "add", watch_id, reason, note?, path?, brand?, name?, url?, image?}   flag a watch (again = update its open flag)
// POST {action: "status", ids: [n], status, outcome?}                                  settle a flag, or reopen it
export async function onRequestGet({ request, env }) {
  const status = new URL(request.url).searchParams.get("status") || "open";
  if (!STATUS.includes(status)) return json({ error: "Bad status" }, 400);
  const { results } = await env.DB.prepare("SELECT * FROM watch_flags WHERE status = ? ORDER BY id DESC LIMIT 500").bind(status).all();
  const n = await env.DB.prepare("SELECT status, COUNT(*) n FROM watch_flags GROUP BY status").all();
  return json({ flags: results, counts: Object.fromEntries(n.results.map(r => [r.status, r.n])) });
}
export async function onRequestPost({ request, env }) {
  if (!/^application\/json\b/i.test(request.headers.get("content-type") || "")) return json({ error: "Expected JSON" }, 415);   // another site's form can't post here
  let b; try { b = await request.json() } catch { return json({ error: "Expected JSON" }, 400) }
  if (b.action === "add") {
    let f; try { f = cleanFlag(b) } catch (e) { return json({ error: e.message }, 400) }
    await env.DB.prepare(`INSERT INTO watch_flags (watch_id, reason, note, path, brand, name, url, image) VALUES (?,?,?,?,?,?,?,?)
      ON CONFLICT (watch_id) WHERE status = 'open' DO UPDATE SET reason = excluded.reason, note = excluded.note, path = excluded.path,
        brand = excluded.brand, name = excluded.name, url = excluded.url, image = excluded.image, created_at = datetime('now')`)
      .bind(f.watch_id, f.reason, f.note, f.path, f.brand, f.name, f.url, f.image).run();
    return json({ ok: true });
  }
  if (b.action === "status") {
    if (!STATUS.includes(b.status)) return json({ error: "Bad status" }, 400);
    const ids = (Array.isArray(b.ids) ? b.ids : []).filter(Number.isInteger).slice(0, 90);
    if (!ids.length) return json({ error: "No ids" }, 400);
    const outcome = b.outcome == null ? null : String(b.outcome).slice(0, 300);
    try {
      await env.DB.prepare(`UPDATE watch_flags SET status = ?, outcome = ?, decided_at = CASE WHEN ? = 'open' THEN NULL ELSE datetime('now') END
        WHERE id IN (${ids.map(() => "?").join(",")})`).bind(b.status, outcome, b.status, ...ids).run();
    } catch (e) {
      if (/UNIQUE/i.test(e.message || "")) return json({ error: "This watch already has an open flag" }, 409);
      throw e;
    }
    return json({ ok: true });
  }
  return json({ error: "Bad action" }, 400);
}
