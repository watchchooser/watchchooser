import { json, safeEqual } from "../../lib/server.js";
import { insertProposed, sweep } from "../../lib/news.js";
// The news task adds its proposed posts here (they wait in /admin/news for review; nothing is published).
// POST {run_label: "2026-12-13", posts: [{title, summary, body, sources: [{title, url}], review_notes}]}
// Needs the header  Authorization: Bearer <NEWS_INGEST_TOKEN>  (a secret set on the Cloudflare Pages project).
// The usual route is the Cloudflare connector writing to D1 directly; this is the fallback.
export async function onRequestPost({ request, env }) {
  if (!env.NEWS_INGEST_TOKEN) return json({ error: "News ingest is not configured (set NEWS_INGEST_TOKEN)" }, 503);
  const auth = request.headers.get("Authorization") || "";
  if (!auth.startsWith("Bearer ") || !safeEqual(auth.slice(7), env.NEWS_INGEST_TOKEN)) return json({ error: "Not allowed" }, 401);
  let b; try { b = await request.json() } catch { return json({ error: "Bad request" }, 400) }
  try {
    await sweep(env.DB);
    const r = await insertProposed(env.DB, b.posts, String(b.run_label || "").slice(0, 40));
    return json({ ok: true, ...r });
  } catch (e) {
    return json({ error: e.message || String(e) }, 400);
  }
}
