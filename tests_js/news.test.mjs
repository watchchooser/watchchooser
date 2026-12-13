// Watch news: lib/news.js, the admin API, the ingest endpoint and the public blog, run against a real SQLite database
// (node:sqlite) wrapped to look like Cloudflare D1, with the real schema.sql. Run: node --test tests_js/
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import * as N from "../lib/news.js";
import * as admin from "../functions/api/admin/news.js";
import * as ingest from "../functions/api/news-ingest.js";
import * as blog from "../functions/blog/[[path]].js";

// ---- a small D1 stand-in --------------------------------------------------------------------------------------
function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("../schema.sql", import.meta.url), "utf8"));
  const stmt = (sql, args = []) => ({
    bind: (...a) => stmt(sql, a),
    all: async () => ({ results: db.prepare(sql).all(...args).map(r => ({ ...r })) }),
    first: async col => { const r = db.prepare(sql).get(...args); return r ? (col ? r[col] : { ...r }) : null },
    run: async () => { const r = db.prepare(sql).run(...args); return { meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid) } } },
  });
  return { prepare: sql => stmt(sql), batch: async ss => Promise.all(ss.map(s => s.run())), raw: db };
}
const TPL = name => `<html><head><title>__WC_TITLE__ | Watch Chooser</title><link rel="canonical" href="https://watchchooser.com/blog/__WC_SUB__">`
  + `<script type="application/ld+json">{"name":"__WC_TITLE__","item":"https://watchchooser.com/blog/__WC_SUB__"}</script>__WC_HEAD_HTML__</head>`
  + `<body data-t="${name}">__WC_BODY_HTML__</body></html>`;
function env(DB) {
  return {
    DB, NEWS_INGEST_TOKEN: "secret-token",
    ASSETS: { fetch: async u => { const p = new URL(u).pathname; const m = p.match(/^\/_tpl\/(blog-(?:index|post))\.html$/);
      return m ? new Response(TPL(m[1])) : p === "/404.html" ? new Response("<h1>Page not found</h1>") : new Response("", { status: 404 }) } },
  };
}
const ctx = (e, method, path, body, headers = {}) => ({
  env: e, waitUntil: p => p, next: async () => new Response("", { status: 404 }),
  request: new Request("https://watchchooser.com" + path, { method, headers: body ? { "content-type": "application/json", ...headers } : headers, body: body ? JSON.stringify(body) : undefined }),
});
const adminGet = async (e, qs = "view=proposed") => (await admin.onRequestGet(ctx(e, "GET", "/api/admin/news?" + qs))).json();
const adminPost = async (e, body) => { const r = await admin.onRequestPost(ctx(e, "POST", "/api/admin/news", body)); return { status: r.status, ...(await r.json()) } };
const page = async (e, path) => { const r = await blog.onRequestGet(ctx(e, "GET", path)); return { status: r.status, text: await r.text(), r } };
const POSTS = [
  { title: "Swiss watch exports keep climbing", summary: "October was up 9.1%.", body: "Exports rose.\n\n## The US\n\n- up 60.8%\n- a low base", sources: [{ title: "JCK", url: "https://www.jckonline.com/x" }], review_notes: "Check YTD" },
  { title: "GPHG 2026 winners", summary: "Rexhepi wins.", body: "See [Baltic](/brands/baltic/) and **more**.", sources: [] },
  { title: "Microbrand picks", summary: "", body: "Small brands.", sources: "Oracle of Time | https://oracleoftime.com/x" },
];
async function seeded() {
  const e = env(d1());
  const r = await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { run_label: "2026-12-09", posts: POSTS }, { Authorization: "Bearer secret-token" }));
  assert.equal(r.status, 200);
  return e;
}
const ago = (e, col, days, id) => e.DB.raw.prepare(`UPDATE news_posts SET ${col} = datetime('now', ?) WHERE id = ?`).run(`-${days} days`, id);

// ---- pure helpers -----------------------------------------------------------------------------------------------
test("markdown is escaped and only safe links survive", () => {
  const h = N.renderMarkdown('Hi <script>alert(1)</script> [x](javascript:alert(1)) [ok](https://a.example/?a=1&b=2) [own](/brands/baltic/) "q"');
  assert.ok(!h.includes("<script") && h.includes("&lt;script&gt;"));
  assert.ok(!/href="javascript/i.test(h));
  assert.ok(h.includes('href="https://a.example/?a=1&amp;b=2" rel="noopener" target="_blank"'));
  assert.ok(h.includes('<a href="/brands/baltic/">own</a>'));
  assert.ok(!N.renderMarkdown("[a](//evil.example)").includes("href"));
  assert.ok(!N.renderMarkdown('[a](https://x.example/"onmouseover="x)').includes('"onmouseover'));
});
test("markdown blocks", () => {
  const h = N.renderMarkdown("# Big\n\nOne\ntwo\n\n- a\n- b\n\n1. c\n\n> quoted *words*\n\n---\n\n**bold**");
  assert.ok(h.includes("<h2>Big</h2>"), "a # heading becomes h2 (the title is the only h1)");
  assert.ok(h.includes("<p>One two</p>") && h.includes("<ul><li>a</li><li>b</li></ul>") && h.includes("<ol><li>c</li></ol>"));
  assert.ok(h.includes("<blockquote><p>quoted <em>words</em></p></blockquote>") && h.includes("<hr>") && h.includes("<strong>bold</strong>"));
});
test("slugs and sources", () => {
  assert.equal(N.slugify("Porsche Design × Hodinkee: Chronograph 1!"), "porsche-design-hodinkee-chronograph-1");
  assert.equal(N.slugify("Arsène & Co"), "arsene-and-co");
  assert.equal(N.slugify("???"), "post");
  assert.deepEqual(N.parseSources("JCK | https://jck.example/a\nhttps://www.fratello.example/b\n"), [{ title: "JCK", url: "https://jck.example/a" }, { title: "fratello.example", url: "https://www.fratello.example/b" }]);
  assert.throws(() => N.parseSources("Bad | javascript:alert(1)"), /not a web address/);
  assert.throws(() => N.cleanPost({ title: "x", body: "y" }), /Title needs/);
  assert.throws(() => N.cleanPost({ title: "Fine title", body: "y", slug: "Bad Slug" }), /Address/);
});
test("template tokens are escaped for their context", () => {
  const out = N.fillTemplate(TPL("x"), { TITLE: 'A "B" </script> & C', SUB: "a-b/", BODY_HTML: "<p>ok</p>", HEAD_HTML: "<meta x>" });
  assert.ok(out.includes("<title>A &quot;B&quot; &lt;/script&gt; &amp; C | Watch Chooser</title>"));
  assert.ok(out.includes('"name":"A \\"B\\" \\u003c/script> & C"'), "inside ld+json: JSON-escaped, no closing script tag");
  assert.ok(out.includes("<p>ok</p>") && out.includes("<meta x>"));
});
test("dates show in Los Angeles time", () => {
  assert.equal(N.formatDate("2026-12-10 05:30:00"), "9 December 2026");
  assert.equal(N.localDay("2026-12-14 03:00:00"), "2026-12-13");    // Sunday evening run, Monday in UTC
});

// ---- ingest ------------------------------------------------------------------------------------------------------
test("ingest needs the token, adds proposed posts, skips repeats, caps at 20", async () => {
  const e = env(d1());
  assert.equal((await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { posts: POSTS }))).status, 401);
  assert.equal((await ingest.onRequestPost(ctx({ ...e, NEWS_INGEST_TOKEN: "" }, "POST", "/api/news-ingest", { posts: POSTS }, { Authorization: "Bearer x" }))).status, 503);
  const auth = { Authorization: "Bearer secret-token" };
  let j = await (await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { posts: POSTS }, auth))).json();
  assert.equal(j.inserted.length, 3);
  j = await (await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { posts: [POSTS[0], { ...POSTS[0], title: "Swiss watch exports keep climbing again" }] }, auth))).json();
  assert.equal(j.skipped.length, 1);
  assert.equal(j.inserted[0].slug, "swiss-watch-exports-keep-climbing-again");
  const many = Array.from({ length: 21 }, (_, i) => ({ title: "Post number " + i, body: "x" }));
  assert.equal((await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { posts: many }, auth))).status, 400);
});

// ---- review flow ---------------------------------------------------------------------------------------------------
test("proposed posts are listed for review with rendered text and are not public", async () => {
  const e = await seeded();
  const j = await adminGet(e);
  assert.equal(j.posts.length, 3);
  assert.deepEqual(j.counts, { proposed: 3, published: 0, archive: 0 });
  const p = j.posts.find(x => x.title.startsWith("Swiss"));
  assert.ok(p.html.includes("<h2>The US</h2>") && p.sources[0].title === "JCK" && p.review_notes === "Check YTD");
  assert.equal((await page(e, `/blog/${p.slug}/`)).status, 404);
  assert.ok((await page(e, "/blog/")).text.includes("No news posts yet"));
});

test("approve publishes with today's date; approve-all from a week; reject; pull; republish gets a new date", async () => {
  const e = await seeded();
  const ids = (await adminGet(e)).posts.map(p => p.id);
  let r = await adminPost(e, { action: "approve", ids: [ids[0]] });
  assert.equal(r.changed, 1);
  const pub = (await adminGet(e, "view=published")).posts[0];
  const today = e.DB.raw.prepare("SELECT date('now') d").get().d;
  assert.equal(pub.published_at.slice(0, 10), today);
  r = await adminPost(e, { action: "approve", ids });                      // "approve all from this week"
  assert.equal(r.changed, 2); assert.equal(r.skipped, 1);
  assert.equal(r.counts.published, 3);
  r = await adminPost(e, { action: "reject", ids: [ids[1]] });              // only proposed posts can be rejected
  assert.equal(r.changed, 0);
  r = await adminPost(e, { action: "pull", ids: [ids[1]] });
  assert.equal(r.changed, 1); assert.equal(r.counts.archive, 1);
  const pulled = (await adminGet(e, "view=archive")).posts[0];
  assert.equal(pulled.status, "pulled");
  assert.equal((await page(e, `/blog/${pulled.slug}/`)).status, 404, "pulled posts leave the site at once");
  ago(e, "published_at", 5, ids[1]);
  await adminPost(e, { action: "approve", ids: [ids[1]] });
  const again = (await adminGet(e, "view=published")).posts.find(p => p.id === ids[1]);
  assert.equal(again.published_at.slice(0, 10), today, "publishing from the archive sets a new date");
});

test("edits: published posts get an Updated date and keep their address", async () => {
  const e = await seeded();
  const [p] = (await adminGet(e)).posts;
  let r = await adminPost(e, { action: "edit", id: p.id, post: { title: "A better title", slug: "better-title", body: "New **text**", sources: "Src | https://s.example/1" } });
  assert.equal(r.status, 200); assert.equal(r.post.slug, "better-title"); assert.equal(r.post.updated_at, null);
  assert.deepEqual(r.post.sources, [{ title: "Src", url: "https://s.example/1" }]);
  await adminPost(e, { action: "approve", ids: [p.id] });
  r = await adminPost(e, { action: "edit", id: p.id, post: { slug: "another" } });
  assert.equal(r.status, 400); assert.match(r.error, /can't change/);
  r = await adminPost(e, { action: "edit", id: p.id, post: { body: "Fixed a typo" } });
  assert.ok(r.post.updated_at);
  r = await adminPost(e, { action: "edit", id: p.id, post: { title: "x" } });
  assert.equal(r.status, 400);
  const other = (await adminGet(e)).posts[0];
  r = await adminPost(e, { action: "edit", id: other.id, post: { slug: "better-title" } });
  assert.equal(r.status, 409);
  assert.ok((await adminPost(e, { action: "preview", post: { body: "**b**" } })).html.includes("<strong>b</strong>"));
});

test("7 days unreviewed: archive; 45 days in the archive: deleted; published posts are kept", async () => {
  const e = await seeded();
  const ids = (await adminGet(e)).posts.map(p => p.id);
  await adminPost(e, { action: "approve", ids: [ids[2]] });
  ago(e, "drafted_at", 8, ids[0]);
  ago(e, "drafted_at", 6, ids[1]);
  ago(e, "published_at", 400, ids[2]);
  let j = await adminGet(e);
  assert.deepEqual(j.posts.map(p => p.id), [ids[1]]);
  const arch = (await adminGet(e, "view=archive")).posts;
  assert.equal(arch[0].status, "expired");
  assert.equal(arch[0].status_at.slice(0, 10), e.DB.raw.prepare("SELECT date('now', '-1 days') d").get().d, "archive clock starts at the 7-day mark");
  ago(e, "status_at", 46, ids[0]);
  j = await adminGet(e, "view=archive");
  assert.equal(j.posts.length, 0);
  assert.equal(j.counts.published, 1, "published posts never expire");
  await adminPost(e, { action: "reject", ids: [ids[1]] });
  ago(e, "status_at", 44, ids[1]);
  assert.equal((await adminGet(e, "view=archive")).posts.length, 1);
});

test("admin search over the published archive (words and dates)", async () => {
  const e = await seeded();
  const ids = (await adminGet(e)).posts.map(p => p.id);
  await adminPost(e, { action: "approve", ids });
  assert.equal((await adminGet(e, "view=published&q=rexhepi")).posts.length, 1);
  assert.equal((await adminGet(e, "view=published&q=swiss%20low")).posts.length, 1);
  assert.equal((await adminGet(e, "view=published&q=100%25")).posts.length, 0, "% is matched literally");
  ago(e, "published_at", 60, ids[0]);
  const from = e.DB.raw.prepare("SELECT date('now', '-7 days') d").get().d;
  assert.equal((await adminGet(e, "view=published&from=" + from)).posts.length, 2);
});

test("admin POST rejects form posts and bad input", async () => {
  const e = await seeded();
  const r = await admin.onRequestPost({ env: e, request: new Request("https://watchchooser.com/api/admin/news", { method: "POST", body: "action=approve&ids=1", headers: { "content-type": "application/x-www-form-urlencoded" } }) });
  assert.equal(r.status, 415);
  assert.equal((await adminPost(e, { action: "delete-everything", ids: [1] })).status, 400);
  assert.equal((await adminPost(e, { action: "approve", ids: ["1; DROP TABLE news_posts"] })).status, 400);
});

// ---- public blog -------------------------------------------------------------------------------------------------
test("blog index, post page, search, RSS and sitemap show published posts only", async () => {
  const e = await seeded();
  const ps = (await adminGet(e)).posts;
  const swiss = ps.find(p => p.title.startsWith("Swiss")), gphg = ps.find(p => p.title.startsWith("GPHG"));
  await adminPost(e, { action: "approve", ids: [swiss.id, gphg.id] });
  let r = await page(e, "/blog/");
  assert.equal(r.status, 200);
  assert.ok(r.text.includes(`/blog/${swiss.slug}/`) && r.text.includes(`/blog/${gphg.slug}/`) && !r.text.includes("Microbrand picks"));
  assert.ok(r.text.includes('name="q"') && r.text.includes("application/rss+xml") && !r.text.includes("noindex"));
  r = await page(e, "/blog/?q=rexhepi");
  assert.ok(r.text.includes("1 post match") && r.text.includes(gphg.slug) && !r.text.includes(swiss.slug) && r.text.includes("noindex"));
  r = await page(e, "/blog/?q=microbrand");
  assert.ok(r.text.includes("No posts match"), "search never finds unpublished posts");
  r = await page(e, `/blog/${swiss.slug}/`);
  assert.equal(r.status, 200);
  assert.ok(r.text.includes("<h1>Swiss watch exports keep climbing</h1>") && r.text.includes("Published <time datetime="));
  assert.ok(r.text.includes('"@type":"NewsArticle"') && r.text.includes("<h2>Sources</h2>") && r.text.includes("https://www.jckonline.com/x"));
  assert.ok(!r.text.includes("Check YTD"), "review notes never reach the site");
  assert.ok(r.text.includes(`https://watchchooser.com/blog/${swiss.slug}/`), "canonical address filled in");
  assert.equal((await page(e, `/blog/${swiss.slug}`)).r.status, 301);
  assert.equal((await page(e, "/blog")).r.status, 301);
  assert.equal((await page(e, "/blog/nope/")).status, 404);
  assert.equal((await page(e, "/blog/../admin")).status, 404);
  const rss = (await page(e, "/blog/feed.xml")).text;
  assert.ok(rss.startsWith("<?xml") && rss.includes(`<link>https://watchchooser.com/blog/${swiss.slug}/</link>`) && !rss.includes("Microbrand"));
  const sm = (await page(e, "/blog/sitemap.xml")).text;
  assert.equal((sm.match(/<url>/g) || []).length, 3);
});

test("blog pages: 20 per page with older and newer links", async () => {
  const e = env(d1());
  const auth = { Authorization: "Bearer secret-token" };
  for (let k = 0; k < 2; k++)
    await ingest.onRequestPost(ctx(e, "POST", "/api/news-ingest", { posts: Array.from({ length: 13 }, (_, i) => ({ title: `Story ${k}-${i} here`, body: "x" })) }, auth));
  const ids = (await adminGet(e)).posts.map(p => p.id);
  await adminPost(e, { action: "approve", ids });
  let r = await page(e, "/blog/");
  assert.equal((r.text.match(/<li><article>/g) || []).length, 20);
  assert.ok(r.text.includes("Page 1 of 2") && r.text.includes('href="/blog/?page=2"'));
  r = await page(e, "/blog/?page=2");
  assert.equal((r.text.match(/<li><article>/g) || []).length, 6);
  assert.ok(r.text.includes("noindex"));
});

test("pictures: https or our own path, optionally linked, never script", () => {
  assert.equal(N.renderMarkdown("![A watch](https://a.example/w.jpg)"), '<figure><img src="https://a.example/w.jpg" alt="A watch" loading="lazy"></figure>');
  assert.match(N.renderMarkdown("[![A](/images/a.webp)](/brands/x/y/)"), /<a href="\/brands\/x\/y\/"><img src="\/images\/a.webp"/);
  assert.ok(!N.renderMarkdown("![x](javascript:alert(1))").includes("<img"));
  assert.ok(!N.renderMarkdown('![x" onerror="y](https://a.example/w.jpg)').includes('" onerror="'));
});

test("pages: an edit replaces the page's main content; mailto links are allowed", async () => {
  const { applyEdit, cleanPage, isEditable } = await import("../lib/pages.js");
  const html = '<html><body><header>x</header><main class="list-page prose"><h1>Old</h1><p>old</p></main><footer>f</footer></body></html>';
  const out = applyEdit(html, cleanPage({ title: "For Brands", body: "Hello [us](mailto:ads@watchchooser.com)\n\n## Plans\n\n- one" }));
  assert.match(out, /<main class="list-page prose"><h1>For Brands<\/h1><p>Hello <a href="mailto:ads@watchchooser.com"/);
  assert.match(out, /<footer>f<\/footer>/);
  assert.ok(!out.includes("old"));
  assert.ok(isEditable("/for-brands/") && !isEditable("/brands/"));
});

test("news: article_at is kept as a UTC time", async () => {
  const { cleanPost } = await import("../lib/news.js");
  assert.equal(cleanPost({ title: "Abc def", body: "x", article_at: "2026-12-10T08:30:00Z" }).article_at, "2026-12-10 08:30:00");
  assert.throws(() => cleanPost({ title: "Abc def", body: "x", article_at: "soon" }));
});
