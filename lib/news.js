// Watch news: posts proposed by the news task, reviewed in /admin/news, published at /blog/.
// Shared by functions/api/admin/news.js, functions/api/news-ingest.js and functions/blog/[[path]].js.
// Kept outside functions/ so it isn't turned into a route. Tested by tests_js/news.test.mjs (node --test).

export const SITE = "https://watchchooser.com";
export const EXPIRE_DAYS = 7;      // a proposed post nobody reviewed moves to the archive after this many days
export const ARCHIVE_DAYS = 45;    // expired, rejected and pulled posts are deleted this many days after they were archived
export const PER_PAGE = 20;        // posts per page on /blog/
export const MAX_INGEST = 20;      // posts one news run may propose
export const ARCHIVED = ["expired", "rejected", "pulled"];
export const STATES = ["proposed", "published", ...ARCHIVED];
const TZ = "America/Los_Angeles";

export const escHtml = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function slugify(s) {
  const out = String(s ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/&/g, " and ").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80).replace(/-+$/, "");
  return out || "post";
}
export const validSlug = s => typeof s === "string" && /^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$/.test(s);

/** A link target we are willing to print: our own path ("/brands/x/") or an http(s) address. */
export function safeHref(u) {
  u = String(u ?? "").trim();
  if (/^\/(?!\/)[^\s<>"]*$/.test(u)) return u;
  if (/^mailto:[^\s<>"@]+@[^\s<>"@]+\.[a-z]{2,}$/i.test(u)) return u;
  try { const x = new URL(u); return x.protocol === "https:" || x.protocol === "http:" ? x.href : null } catch { return null }
}

const emph = s => s.replace(/\*\*([^*\n]+?)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*\w])\*([^*\s][^*\n]*?)\*(?=[^*\w]|$)/g, "$1<em>$2</em>");
function inline(raw) {
  const re = /\[([^\]\n]{1,300})\]\(([^)\s]{1,2000})\)/g;
  let out = "", i = 0, m;
  while ((m = re.exec(raw))) {
    out += emph(escHtml(raw.slice(i, m.index)));
    const href = safeHref(m[2]), text = emph(escHtml(m[1]));
    out += href ? `<a href="${escHtml(href)}"${href.startsWith("/") ? "" : ' rel="noopener" target="_blank"'}>${text}</a>` : text;
    i = re.lastIndex;
  }
  return out + emph(escHtml(raw.slice(i)));
}

/** A small, safe Markdown subset: paragraphs, ## headings, lists, > quotes, **bold**, *italic*, [links](url), pictures on their own line, ---.
 *  Everything is escaped first, so no HTML from a post ever reaches the page. */
export function renderMarkdown(md) {
  const lines = String(md ?? "").replace(/\r\n?/g, "\n").split("\n");
  const out = []; let para = [], list = null, quote = [];
  const flushPara = () => { if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = [] } };
  const flushList = () => { if (list) { out.push(`<${list.tag}>${list.items.map(x => `<li>${inline(x)}</li>`).join("")}</${list.tag}>`); list = null } };
  const flushQuote = () => { if (quote.length) { out.push(`<blockquote><p>${inline(quote.join(" "))}</p></blockquote>`); quote = [] } };
  let table = null;
  const flushTable = () => {
    if (!table) return;
    const rows = table.filter(r => !r.every(c => /^:?-{2,}:?$/.test(c))), head = table.length > 1 && table[1].every(c => /^:?-{2,}:?$/.test(c));
    const tr = (r, tag) => `<tr>${r.map((c, i) => `<${tag === "th" || i === 0 && tag === "row" ? "th" : "td"}${tag === "row" && i === 0 ? ' scope="row"' : ""}>${inline(c)}</${tag === "th" || i === 0 && tag === "row" ? "th" : "td"}>`).join("")}</tr>`;
    out.push(`<table>${head ? `<thead>${tr(rows[0], "th")}</thead>` : ""}<tbody>${rows.slice(head ? 1 : 0).map(r => tr(r, "row")).join("")}</tbody></table>`); table = null;
  };
  const flush = () => { flushPara(); flushList(); flushQuote(); flushTable() };
  for (const line of lines) {
    const t = line.trim(); let m;
    if (!t) { flush(); continue }
    if ((m = t.match(/^(#{1,4})\s+(.+)$/))) { flush(); const n = Math.max(2, m[1].length); out.push(`<h${n}>${inline(m[2])}</h${n}>`); continue }   // the page's only h1 is the title
    // a picture on its own line: ![description](https://...), or linked to a page: [![description](https://...)](/brands/x/y/)
    if ((m = t.match(/^(?:!\[([^\]]{0,300})\]\(([^)\s]{1,2000})\)|\[!\[([^\]]{0,300})\]\(([^)\s]{1,2000})\)\]\(([^)\s]{1,2000})\))$/))) {
      const src = safeHref(m[2] || m[4]), link = m[5] && safeHref(m[5]), alt = escHtml(m[1] || m[3] || "");
      if (src && !src.startsWith("http:")) {
        const img = `<img src="${escHtml(src)}" alt="${alt}" loading="lazy">`;
        flush(); out.push(`<figure>${link ? `<a href="${escHtml(link)}"${link.startsWith("/") ? "" : ' rel="noopener" target="_blank"'}>${img}</a>` : img}</figure>`); continue;
      }
    }
    if (/^\|.*\|$/.test(t)) {                    // a table: | a | b | rows, the second row being |---|---|
      flushPara(); flushList(); flushQuote(); (table ||= []).push(t.slice(1, -1).split("|").map(c => c.trim())); continue;
    }
    if (table) flushTable();
    if (/^(?:-{3,}|\*{3,})$/.test(t)) { flush(); out.push("<hr>"); continue }
    if ((m = t.match(/^>\s?(.*)$/))) { flushPara(); flushList(); quote.push(m[1]); continue }
    if ((m = t.match(/^[-*]\s+(.+)$/)) || (m = t.match(/^\d{1,3}[.)]\s+(.+)$/))) {
      const tag = /^[-*]/.test(t) ? "ul" : "ol";
      flushPara(); flushQuote();
      if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] } }
      list.items.push(m[1]); continue;
    }
    if (list && /^\s{2,}/.test(line)) { list.items[list.items.length - 1] += " " + t; continue }
    flushList(); flushQuote(); para.push(t);
  }
  flush();
  return out.join("\n");
}

/** Sources as [{title, url}]: from an array, or from text with one "Title | https://..." (or a bare URL) per line. */
export function parseSources(v) {
  const rows = Array.isArray(v) ? v : String(v ?? "").split("\n").map(l => {
    const t = l.trim(); if (!t) return null;
    const i = t.lastIndexOf("|");
    return i > 0 ? { title: t.slice(0, i).trim(), url: t.slice(i + 1).trim() } : { title: "", url: t };
  });
  const out = [];
  for (const r of rows) {
    if (!r) continue;
    const url = safeHref(r.url);
    if (!url || url.startsWith("/")) throw new Error(`Source is not a web address: ${String(r.url).slice(0, 80)}`);
    let title = String(r.title ?? "").trim().slice(0, 200);
    if (!title) try { title = new URL(url).hostname.replace(/^www\./, "") } catch { title = url }
    out.push({ title, url });
  }
  if (out.length > 40) throw new Error("Keep it to 40 sources or fewer");
  return out;
}
export const sourcesText = list => (list || []).map(s => `${s.title} | ${s.url}`).join("\n");

/** Check and tidy a post's fields. `partial` allows leaving fields out (edits). Throws Error(message) on bad input. */
export function cleanPost(p, partial = false) {
  const out = {};
  const str = (k, min, max, label) => {
    if (p[k] === undefined) { if (!partial && min) throw new Error(`${label} is missing`); return }
    const v = String(p[k] ?? "").trim();
    if (v.length < min) throw new Error(min > 1 ? `${label} needs at least ${min} characters` : `${label} is missing`);
    if (v.length > max) throw new Error(`${label} is too long (max ${max.toLocaleString("en-US")} characters)`);
    out[k] = v;
  };
  str("title", 3, 200, "Title");
  str("summary", 0, 500, "Summary");
  str("body", 1, 60000, "Text");
  str("review_notes", 0, 5000, "Review notes");
  str("run_label", 0, 40, "Run label");
  if (p.slug !== undefined && p.slug !== "") {
    if (!validSlug(p.slug)) throw new Error("Address may only use a-z, 0-9 and dashes");
    out.slug = p.slug;
  }
  if (p.sources !== undefined) out.sources = JSON.stringify(parseSources(p.sources));
  if (p.article_at !== undefined && p.article_at !== "" && p.article_at !== null) {   // when the original article came out
    const d = new Date(String(p.article_at));
    if (isNaN(d)) throw new Error("Article date is not a date");
    out.article_at = d.toISOString().replace("T", " ").slice(0, 19);
  }
  return out;
}

/** Dates are stored as SQLite UTC text ("2026-12-10 05:30:00"). */
export const toDate = s => s ? new Date(String(s).replace(" ", "T") + (/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? "" : "Z")) : null;
export const isoDate = s => { const d = toDate(s); return d && !isNaN(d) ? d.toISOString() : null };
export function formatDate(s) {
  const d = toDate(s); if (!d || isNaN(d)) return "";
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: TZ }).format(d);
}
export function localDay(s) {          // "2026-12-09" in Los Angeles time
  const d = toDate(s); if (!d || isNaN(d)) return "";
  return new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: TZ }).format(d);
}

/** Proposed posts older than EXPIRE_DAYS move to the archive; archived posts older than ARCHIVE_DAYS are deleted.
 *  Cloudflare Pages has no timer, so this runs when the admin News page or the blog is used, and on each news run. */
export function sweepStatements(db) {
  return [
    db.prepare(`UPDATE news_posts SET status = 'expired', status_at = datetime(drafted_at, ?)
                WHERE status = 'proposed' AND drafted_at < datetime('now', ?)`).bind(`+${EXPIRE_DAYS} days`, `-${EXPIRE_DAYS} days`),
    db.prepare(`DELETE FROM news_posts WHERE status IN ('expired', 'rejected', 'pulled') AND status_at < datetime('now', ?)`).bind(`-${ARCHIVE_DAYS} days`),
  ];
}
export const sweep = db => db.batch(sweepStatements(db));

/** WHERE clause for a text search over title, summary and text: every word must appear (case-insensitive). */
export function searchClause(q) {
  const terms = String(q ?? "").toLowerCase().slice(0, 100).split(/\s+/).filter(Boolean).slice(0, 6)
    .map(t => "%" + t.replace(/[\\%_]/g, c => "\\" + c) + "%");
  return { sql: terms.map(() => "(title || ' ' || COALESCE(summary, '') || ' ' || body) LIKE ? ESCAPE '\\'").join(" AND "), args: terms };
}

/** A slug nobody uses yet: "title", then "title-2", "title-3"... */
export async function freeSlug(db, base, exceptId = null) {
  base = slugify(base);
  for (let n = 1; n < 200; n++) {
    const s = n === 1 ? base : `${base.slice(0, 76)}-${n}`;
    const row = await db.prepare("SELECT id FROM news_posts WHERE slug = ?").bind(s).first();
    if (!row || row.id === exceptId) return s;
  }
  throw new Error("Could not find a free address for this post");
}

/** Add proposed posts (from the news task). Skips a post whose title matches one from the last 30 days. */
export async function insertProposed(db, posts, runLabel = "") {
  if (!Array.isArray(posts) || !posts.length) throw new Error("No posts");
  if (posts.length > MAX_INGEST) throw new Error(`At most ${MAX_INGEST} posts per run`);
  const inserted = [], skipped = [];
  for (const raw of posts) {
    const p = cleanPost(raw);
    const dup = await db.prepare("SELECT id FROM news_posts WHERE lower(title) = lower(?) AND drafted_at > datetime('now', '-30 days')").bind(p.title).first();
    if (dup) { skipped.push({ title: p.title, reason: "already proposed in the last 30 days" }); continue }
    const slug = await freeSlug(db, p.slug || p.title);
    const r = await db.prepare(`INSERT INTO news_posts (slug, title, summary, body, sources, review_notes, run_label, article_at, status, drafted_at, status_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'proposed', datetime('now'), datetime('now'))`)
      .bind(slug, p.title, p.summary || "", p.body, p.sources || "[]", p.review_notes || "", p.run_label || runLabel || "", p.article_at || null).run();
    inserted.push({ id: r.meta && r.meta.last_row_id, slug, title: p.title });
  }
  return { inserted, skipped };
}

/** Fill a page shell built by seo_build.blog_templates. Tokens look like __WC_NAME__; values are JSON-escaped inside
 *  ld+json scripts and HTML-escaped everywhere else, except tokens ending in _HTML, which are inserted as they are. */
export function fillTemplate(tpl, vars) {
  return tpl.split(/(<script type="application\/ld\+json">[\s\S]*?<\/script>)/).map((part, i) => part.replace(/__WC_([A-Z_]+?)__/g, (m, k) => {
    if (!(k in vars)) return m;
    const v = String(vars[k] ?? "");
    if (k.endsWith("_HTML")) return v;
    return i % 2 ? JSON.stringify(v).slice(1, -1).replace(/</g, "\\u003c") : escHtml(v);
  })).join("");
}

export const ldScript = obj => `<script type="application/ld+json">${JSON.stringify(obj).replace(/</g, "\\u003c")}</script>`;

export function articleLd(post) {
  const url = `${SITE}/blog/${post.slug}/`;
  return {
    "@context": "https://schema.org", "@type": "NewsArticle", headline: post.title.slice(0, 110), description: post.summary || undefined,
    datePublished: isoDate(post.published_at), dateModified: isoDate(post.updated_at || post.published_at), mainEntityOfPage: url, url,
    author: { "@type": "Organization", name: "Watch Chooser", url: SITE }, publisher: { "@type": "Organization", name: "Watch Chooser", url: SITE },
  };
}

const rfc822 = s => { const d = toDate(s); return d && !isNaN(d) ? d.toUTCString() : "" };
const xml = s => escHtml(s);
export function rssFeed(posts) {
  const items = posts.map(p => `<item><title>${xml(p.title)}</title><link>${SITE}/blog/${p.slug}/</link><guid isPermaLink="true">${SITE}/blog/${p.slug}/</guid>`
    + `<pubDate>${rfc822(p.published_at)}</pubDate><description>${xml(p.summary || "")}</description></item>`).join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Watch Chooser: watch news</title><link>${SITE}/blog/</link>`
    + `<description>New watch releases and industry news, checked by a person before publishing.</description><language>en</language>\n${items}\n</channel></rss>\n`;
}
export function blogSitemap(posts) {
  const urls = [`<url><loc>${SITE}/blog/</loc></url>`].concat(posts.map(p =>
    `<url><loc>${SITE}/blog/${p.slug}/</loc><lastmod>${(isoDate(p.updated_at || p.published_at) || "").slice(0, 10)}</lastmod></url>`));
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join("\n")}\n</urlset>\n`;
}
