import { renderMarkdown, fillTemplate, escHtml, searchClause, sweep, formatDate, isoDate, articleLd, ldScript, rssFeed, blogSitemap, PER_PAGE } from "../../lib/news.js";
// The public watch news section, served from the database so that approving, editing or pulling a post in
// /admin/news shows at once (no rebuild). Page shells come from /_tpl/ (written by seo_build.blog_templates).
//   /blog/              newest first, ?q= searches published posts only, ?page=2...
//   /blog/<slug>/       one post (published only)
//   /blog/feed.xml      RSS        /blog/sitemap.xml   for search engines (listed in /sitemap.xml)

const tpl = {};
let lastSweep = 0;
const HTML = { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=60" };
const RSS_LINK = '<link rel="alternate" type="application/rss+xml" title="Watch Chooser: watch news" href="/blog/feed.xml">';

async function template(env, url, name) {
  if (!tpl[name]) {
    const r = await env.ASSETS.fetch(new URL(`/_tpl/${name}.html`, url));
    if (!r.ok) throw new Error(`page template ${name} missing`);
    tpl[name] = await r.text();
  }
  return tpl[name];
}

async function notFound(env, url) {
  const r = await env.ASSETS.fetch(new URL("/404.html", url));
  return new Response(r.ok ? await r.text() : "Not found", { status: 404, headers: { "content-type": "text/html; charset=utf-8" } });
}

const dateTag = s => `<time datetime="${escHtml((isoDate(s) || "").slice(0, 10))}">${escHtml(formatDate(s))}</time>`;

async function index(env, url) {
  const q = (url.searchParams.get("q") || "").trim().slice(0, 100);
  const pageNo = Math.max(1, Math.min(1000, parseInt(url.searchParams.get("page"), 10) || 1));
  const s = searchClause(q);
  const where = "status = 'published'" + (s.sql ? " AND " + s.sql : "");
  const total = await env.DB.prepare(`SELECT COUNT(*) AS n FROM news_posts WHERE ${where}`).bind(...s.args).first("n");
  const { results } = await env.DB.prepare(`SELECT slug, title, summary, published_at, updated_at FROM news_posts WHERE ${where}
    ORDER BY published_at DESC, id DESC LIMIT ? OFFSET ?`).bind(...s.args, PER_PAGE, (pageNo - 1) * PER_PAGE).all();
  const pages = Math.max(1, Math.ceil(total / PER_PAGE));
  const link = n => "/blog/" + (q || n > 1 ? "?" + new URLSearchParams({ ...(q ? { q } : {}), ...(n > 1 ? { page: String(n) } : {}) }) : "");
  const items = results.map(p => `<li><article><h2><a href="/blog/${escHtml(p.slug)}/">${escHtml(p.title)}</a></h2>`
    + `<p class="post-meta">${dateTag(p.published_at)}</p>${p.summary ? `<p>${escHtml(p.summary)}</p>` : ""}</article></li>`).join("");
  const body = `<main class="list-page blog"><h1>Watch News</h1>
<p class="lede">New releases, industry news and what it means when you are choosing a watch. Every post is read and approved by a person before it goes up.</p>
<form class="blog-search" action="/blog/" method="get" role="search"><input type="search" name="q" value="${escHtml(q)}" placeholder="Search watch news" aria-label="Search watch news" maxlength="100"><button type="submit">Search</button></form>
${q ? `<p class="blog-found">${total ? `${total} post${total === 1 ? "" : "s"} match` : "No posts match"} “${escHtml(q)}”. <a href="/blog/">Show all news</a></p>` : ""}
${items ? `<ol class="blog-list">${items}</ol>` : (q ? "" : `<p>No news posts yet. Check back soon.</p>`)}
${pages > 1 ? `<nav class="pager" aria-label="Pages">${pageNo > 1 ? `<a href="${escHtml(link(pageNo - 1))}" rel="prev">← Newer</a>` : ""}<span>Page ${pageNo} of ${pages}</span>${pageNo < pages ? `<a href="${escHtml(link(pageNo + 1))}" rel="next">Older →</a>` : ""}</nav>` : ""}
</main>`;
  const head = RSS_LINK + (q || pageNo > 1 ? '<meta name="robots" content="noindex,follow">' : "");
  const html = fillTemplate(await template(env, url, "blog-index"), {
    TITLE: q ? `Search: ${q}` : "Watch News", DESC: "New watch releases and watch industry news, with links to compare the watches on Watch Chooser.",
    SUB: "", BODY_HTML: body, HEAD_HTML: head,
  });
  return new Response(html, { headers: HTML });
}

async function post(env, url, slug) {
  const p = await env.DB.prepare("SELECT * FROM news_posts WHERE slug = ? AND status = 'published'").bind(slug).first();
  if (!p) return notFound(env, url);
  let sources = []; try { sources = JSON.parse(p.sources || "[]") } catch { }
  const updated = p.updated_at && formatDate(p.updated_at) !== formatDate(p.published_at) ? ` · Updated ${dateTag(p.updated_at)}` : "";   // same-day fixes don't clutter the date line
  const body = `<main class="post"><article><h1>${escHtml(p.title)}</h1>
<p class="post-meta">Published ${dateTag(p.published_at)}${updated}</p>
${p.summary ? `<p class="lede">${escHtml(p.summary)}</p>` : ""}
<div class="post-body">${renderMarkdown(p.body)}</div>
${sources.length ? `<section class="post-sources"><h2>Sources</h2><ul>${sources.map(s => `<li><a href="${escHtml(s.url)}" rel="noopener" target="_blank">${escHtml(s.title)}</a></li>`).join("")}</ul></section>` : ""}
</article><p class="post-back"><a href="/blog/">← All watch news</a></p></main>`;
  const html = fillTemplate(await template(env, url, "blog-post"), {
    TITLE: p.title, DESC: p.summary || p.title, SUB: `${p.slug}/`, BODY_HTML: body, HEAD_HTML: RSS_LINK + ldScript(articleLd(p)),
  });
  return new Response(html, { headers: HTML });
}

async function latest(env, n) {
  return (await env.DB.prepare(`SELECT slug, title, summary, published_at, updated_at FROM news_posts WHERE status = 'published'
    ORDER BY published_at DESC, id DESC LIMIT ?`).bind(n).all()).results;
}

export async function onRequestGet(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const path = url.pathname;
  if (Date.now() - lastSweep > 3600e3) { lastSweep = Date.now(); context.waitUntil(sweep(env.DB).catch(() => { lastSweep = 0 })) }
  if (path === "/blog") return Response.redirect(url.origin + "/blog/" + url.search, 301);
  if (path === "/blog/") return index(env, url);
  if (path === "/blog/feed.xml") return new Response(rssFeed(await latest(env, 20)), { headers: { "content-type": "application/rss+xml; charset=utf-8", "cache-control": "public, max-age=300" } });
  if (path === "/blog/sitemap.xml") return new Response(blogSitemap(await latest(env, 50000)), { headers: { "content-type": "application/xml; charset=utf-8", "cache-control": "public, max-age=3600" } });
  const m = path.match(/^\/blog\/([a-z0-9-]{1,80})(\/?)$/);
  if (!m) return notFound(env, url);
  if (!m[2]) return Response.redirect(`${url.origin}/blog/${m[1]}/`, 301);
  return post(env, url, m[1]);
}
