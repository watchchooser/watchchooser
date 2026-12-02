import { json } from "../../../lib/server.js";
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
