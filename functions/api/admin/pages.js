import { json } from "../../../lib/server.js";
import { EDITABLE, cleanPage, mainHTML } from "../../../lib/pages.js";
// Edit the information pages (/admin/pages). Admin login only (functions/_middleware.js).
// GET                                   the pages and any saved edits
// POST {action: "save", path, title, body}    save an edit (live at once)
// POST {action: "reset", path}                 go back to the page as the site builds it
// POST {action: "preview", title, body}        the edited main content as HTML

export async function onRequestGet({ env }) {
  const { results } = await env.DB.prepare("SELECT path, title, body, updated_at FROM site_pages").all();
  const by = Object.fromEntries(results.map(r => [r.path, r]));
  return json({ pages: EDITABLE.map(([path, label]) => ({ path, label, edit: by[path] || null })) });
}

export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json() } catch { return json({ error: "Bad request" }, 400) }
  try {
    if (b.action === "preview") return json({ html: mainHTML(cleanPage(b)) + "</main>" });
    if (!EDITABLE.some(([p]) => p === b.path)) return json({ error: "That page can't be edited here" }, 400);
    if (b.action === "reset") { await env.DB.prepare("DELETE FROM site_pages WHERE path = ?").bind(b.path).run(); return json({ ok: true }) }
    if (b.action !== "save") return json({ error: "Unknown action" }, 400);
    const p = cleanPage(b);
    await env.DB.prepare(`INSERT INTO site_pages (path, title, body, updated_at) VALUES (?, ?, ?, datetime('now'))
      ON CONFLICT(path) DO UPDATE SET title = excluded.title, body = excluded.body, updated_at = excluded.updated_at`).bind(b.path, p.title, p.body).run();
    return json({ ok: true });
  } catch (e) { return json({ error: e.message || String(e) }, 400) }
}
