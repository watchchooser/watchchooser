import { json } from "../../../lib/server.js";
import { sweep, cleanPost, searchClause, freeSlug, renderMarkdown, ARCHIVED } from "../../../lib/news.js";
// Watch news review (/admin/news). Admin login only (functions/_middleware.js).
// GET  ?view=proposed|published|archive&q=words&from=YYYY-MM-DD&to=YYYY-MM-DD
// POST {action: "approve" | "reject" | "pull", ids: [..]}      approve also publishes archived posts again (new publish date)
// POST {action: "edit", id, post: {title, summary, body, sources, slug, review_notes}}
// POST {action: "preview", post: {body}}                       the text as it will look on the site

const VIEWS = { proposed: ["proposed"], published: ["published"], archive: ARCHIVED };

async function counts(db) {
  const { results } = await db.prepare("SELECT status, COUNT(*) AS n FROM news_posts GROUP BY status").all();
  const by = Object.fromEntries(results.map(r => [r.status, r.n]));
  return { proposed: by.proposed || 0, published: by.published || 0, archive: ARCHIVED.reduce((a, s) => a + (by[s] || 0), 0) };
}

export async function onRequestGet({ request, env }) {
  const u = new URL(request.url);
  const view = VIEWS[u.searchParams.get("view")] ? u.searchParams.get("view") : "proposed";
  await sweep(env.DB);
  const where = [`status IN (${VIEWS[view].map(() => "?").join(",")})`], args = [...VIEWS[view]];
  const q = searchClause(u.searchParams.get("q"));
  if (q.sql) { where.push(q.sql); args.push(...q.args) }
  const dateCol = view === "published" ? "published_at" : view === "archive" ? "status_at" : "drafted_at";
  for (const [k, op] of [["from", ">="], ["to", "<"]]) {
    const d = u.searchParams.get(k);
    if (d && /^\d{4}-\d{2}-\d{2}$/.test(d)) { where.push(`${dateCol} ${op} datetime(?, ?)`); args.push(d, k === "to" ? "+1 day" : "+0 days") }
  }
  const order = view === "published" ? "published_at DESC, id DESC" : view === "archive" ? "status_at DESC, id DESC" : "drafted_at DESC, id ASC";
  const limit = Math.min(500, Math.max(1, +u.searchParams.get("limit") || 300));
  const { results } = await env.DB.prepare(`SELECT * FROM news_posts WHERE ${where.join(" AND ")} ORDER BY ${order} LIMIT ${limit}`).bind(...args).all();
  for (const r of results) {
    try { r.sources = JSON.parse(r.sources || "[]") } catch { r.sources = [] }
    r.html = renderMarkdown(r.body);                       // the text as it will look on the site
  }
  const now = await env.DB.prepare("SELECT datetime('now') AS now").first("now");
  return json({ view, posts: results, counts: await counts(env.DB), now });
}

const FROM = { approve: ["proposed", ...ARCHIVED], reject: ["proposed"], pull: ["published"] };
const SET = {
  // the post is dated by its original article (so the news reads in the order things happened), never in the future
  approve: "status = 'published', published_at = COALESCE(MIN(article_at, datetime('now')), datetime('now')), updated_at = NULL",
  reject: "status = 'rejected'",
  pull: "status = 'pulled'",
};

export async function onRequestPost({ request, env }) {
  if (!(request.headers.get("content-type") || "").includes("application/json")) return json({ error: "Send JSON" }, 415);
  let b; try { b = await request.json() } catch { return json({ error: "Bad request" }, 400) }
  const db = env.DB;
  try {
    if (b.action === "preview") return json({ html: renderMarkdown(String((b.post && b.post.body) || "").slice(0, 60000)) });

    if (b.action === "edit") {
      const id = +b.id;
      const row = id && await db.prepare("SELECT * FROM news_posts WHERE id = ?").bind(id).first();
      if (!row) return json({ error: "That post no longer exists (archived posts are deleted after 45 days)" }, 404);
      const p = cleanPost(b.post || {}, true);
      if (p.slug && p.slug !== row.slug) {
        if (row.published_at) return json({ error: "The address can't change once a post has been published (links to it would break)" }, 400);
        if (await freeSlug(db, p.slug, id) !== p.slug) return json({ error: "Another post already uses that address" }, 409);
      }
      const cols = Object.keys(p).filter(k => k !== "run_label");
      if (!cols.length) return json({ error: "Nothing to save" }, 400);
      const sets = cols.map(k => `${k} = ?`);
      if (row.status === "published") sets.push("updated_at = datetime('now')");      // shown as "Updated" on the post
      await db.prepare(`UPDATE news_posts SET ${sets.join(", ")} WHERE id = ?`).bind(...cols.map(k => p[k]), id).run();
      const post = await db.prepare("SELECT * FROM news_posts WHERE id = ?").bind(id).first();
      try { post.sources = JSON.parse(post.sources || "[]") } catch { post.sources = [] }
      return json({ ok: true, post });
    }

    if (!FROM[b.action]) return json({ error: "Unknown action" }, 400);
    const ids = (Array.isArray(b.ids) ? b.ids : [b.id]).map(Number);
    if (!ids.length || ids.length > 500 || ids.some(i => !Number.isInteger(i) || i < 1)) return json({ error: "Bad ids" }, 400);
    const from = FROM[b.action];
    const res = await db.batch(ids.map(i => db.prepare(
      `UPDATE news_posts SET ${SET[b.action]}, status_at = datetime('now'), reviewed_at = datetime('now')
       WHERE id = ? AND status IN (${from.map(() => "?").join(",")})`).bind(i, ...from)));
    const changed = res.reduce((a, r) => a + ((r.meta && r.meta.changes) || 0), 0);
    return json({ ok: true, changed, skipped: ids.length - changed, counts: await counts(db) });
  } catch (e) {
    return json({ error: e.message || String(e) }, 400);
  }
}
