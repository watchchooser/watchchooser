import { json } from "../../../lib/server.js";
import { cleanUrl, findPictures, probe } from "../../../lib/pictures.js";
// Add pictures to listings that have none (/admin/pictures). Admin login only (functions/_middleware.js).
// GET                                  the pictures saved so far, and when "Publish pictures" was last pressed
// POST {action: "find", url}           the pictures behind a pasted link: {page, candidates: [{url, kind}]}
// POST {action: "asis", items:[{watch_id, variant, brand, name, variant_name}]}   keep a listing without a picture ("Publish as is"); asis_undo puts it back
// POST {action: "publish"}             bake the saved pictures into the pages (starts a deploy within about 5 minutes)
// POST {action: "save", watch_id, variant, url, source_url, brand, name, variant_name}   save one (live at once)
// DELETE ?watch_id=..&variant=..       undo one (the listing shows no picture again)
// Saved links show on the site at once; they are built into the pages only after "publish" (pictures-sync.yml, pictures.py).

export async function onRequestGet({ env }) {
  const { results } = await env.DB.prepare("SELECT watch_id, variant, url, source_url, brand, name, variant_name, saved_at FROM image_links ORDER BY saved_at DESC").all();
  const pub = await env.DB.prepare("SELECT requested_at FROM pictures_publish WHERE id = 1").first().catch(() => null);
  const asis = await env.DB.prepare("SELECT watch_id, variant, brand, name, variant_name, saved_at FROM picture_asis ORDER BY saved_at DESC").all().then(r => r.results).catch(() => []);
  return json({ links: results, publish: pub ? pub.requested_at : null, asis });
}

export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch { return json({ error: "Bad request" }, 400) }
  try {
    if (b.action === "publish") {
      await env.DB.prepare(`INSERT INTO pictures_publish (id, requested_at) VALUES (1, datetime('now'))
        ON CONFLICT(id) DO UPDATE SET requested_at = excluded.requested_at`).run();
      const r = await env.DB.prepare("SELECT requested_at FROM pictures_publish WHERE id = 1").first();
      return json({ ok: true, requested_at: r.requested_at });
    }
    if (b.action === "asis") {        // "Publish as is": keep the listing without a picture and take it off the to-do list
      const items = (Array.isArray(b.items) ? b.items : []).slice(0, 500);
      const s = v => (v == null ? null : String(v).slice(0, 200));
      for (const i of items) {
        if (!/^[0-9a-f]{6,40}$/.test(String(i.watch_id || ""))) continue;
        await env.DB.prepare(`INSERT OR REPLACE INTO picture_asis (watch_id, variant, brand, name, variant_name, saved_at) VALUES (?, ?, ?, ?, ?, datetime('now'))`)
          .bind(i.watch_id, String(i.variant || "").slice(0, 200), s(i.brand), s(i.name), s(i.variant_name)).run();
      }
      return json({ ok: true, n: items.length });
    }
    if (b.action === "asis_undo") {
      await env.DB.prepare("DELETE FROM picture_asis WHERE watch_id = ? AND variant = ?").bind(String(b.watch_id || ""), String(b.variant || "")).run();
      return json({ ok: true });
    }
    if (b.action === "find") return json(await findPictures(b.url));
    if (b.action !== "save") return json({ error: "Unknown action" }, 400);
    if (!/^[0-9a-f]{6,40}$/.test(String(b.watch_id || ""))) return json({ error: "Bad listing" }, 400);
    const variant = String(b.variant || "").slice(0, 200);
    const url = cleanUrl(b.url);
    const p = await probe(url);
    if (!p.ok && !b.force) return json({ error: "That address doesn't open as a picture from here" + (p.tiny ? " (it is tiny)" : "") + ". If you can see it in your browser, save it anyway.", can_force: true }, 422);
    const src = b.source_url && b.source_url !== b.url ? cleanUrl(b.source_url) : null;
    const s = v => (v == null ? null : String(v).slice(0, 200));
    await env.DB.prepare(`INSERT INTO image_links (watch_id, variant, url, source_url, brand, name, variant_name, saved_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
      ON CONFLICT(watch_id, variant) DO UPDATE SET url = excluded.url, source_url = excluded.source_url, brand = excluded.brand,
        name = excluded.name, variant_name = excluded.variant_name, saved_at = excluded.saved_at`)
      .bind(b.watch_id, variant, url, src, s(b.brand), s(b.name), s(b.variant_name)).run();
    return json({ ok: true, url });
  } catch (e) { return json({ error: e.message || String(e) }, 400) }
}

export async function onRequestDelete({ request, env }) {
  const u = new URL(request.url);
  await env.DB.prepare("DELETE FROM image_links WHERE watch_id = ? AND variant = ?").bind(u.searchParams.get("watch_id"), u.searchParams.get("variant") || "").run();
  return json({ ok: true });
}
