import test from "node:test";
import assert from "node:assert/strict";
import { cleanUrl, candidatesFromHtml, findPictures, probe } from "../lib/pictures.js";

const resp = (body, type, status = 200, extra = {}) => ({
  status, ok: status < 400, url: extra.url, headers: { get: k => ({ "content-type": type, "content-length": extra.len ?? "50000" })[k.toLowerCase()] ?? null },
  text: async () => body, body: { cancel: async () => {} },
});

test("cleanUrl accepts web addresses, upgrades http, rejects the rest", () => {
  assert.equal(cleanUrl("http://shop.com/a.jpg#x"), "https://shop.com/a.jpg");
  assert.throws(() => cleanUrl("javascript:alert(1)"));
  assert.throws(() => cleanUrl("not a url"));
  assert.throws(() => cleanUrl("https://localhost/a.jpg"));
  assert.throws(() => cleanUrl("https://192.168.1.5/a.jpg"));
});

test("candidatesFromHtml prefers page pictures, resolves relative links, skips logos and svg", () => {
  const html = `<head><meta property="og:image" content="/img/watch.jpg"><link rel="image_src" href="https://cdn.x/y.png">
  <script type="application/ld+json">{"@type":"Product","image":["https://cdn.x/p1.jpg"]}</script></head>
  <body><img src="/logo.png"><img src="/a.svg"><img width="40" src="/tiny.jpg"><img data-src="/gallery/1.jpg"></body>`;
  const c = candidatesFromHtml(html, "https://shop.com/products/w");
  assert.deepEqual(c.map(x => x.url), ["https://shop.com/img/watch.jpg", "https://cdn.x/y.png", "https://cdn.x/p1.jpg", "https://shop.com/gallery/1.jpg"]);
  assert.equal(c[0].kind, "page picture");
});

test("findPictures: a picture link is used as it is", async () => {
  const f = async () => resp("", "image/jpeg");
  const r = await findPictures("https://x.com/w.jpg", f);
  assert.deepEqual(r.candidates, [{ url: "https://x.com/w.jpg", kind: "your link" }]);
});

test("findPictures: a page gives its verified pictures", async () => {
  const f = async u => u.endsWith("/page") ? resp('<title> A  Watch </title><meta property="og:image" content="https://cdn.x/a.jpg"><img src="https://cdn.x/dead.jpg">', "text/html", 200, { url: u })
    : u.includes("dead") ? resp("", "text/html", 404) : resp("", "image/jpeg");
  const r = await findPictures("https://shop.com/page", f);
  assert.deepEqual(r.candidates.map(c => c.url), ["https://cdn.x/a.jpg"]);
  assert.equal(r.page.title, "A Watch");
});

test("findPictures explains a blocked page and a page with no pictures", async () => {
  await assert.rejects(findPictures("https://shop.com/p", async () => resp("", "text/html", 403)), /answered 403/);
  await assert.rejects(findPictures("https://shop.com/p", async () => resp("<p>hi</p>", "text/html")), /No usable picture/);
});

test("probe rejects tiny files, non-pictures and svg", async () => {
  assert.equal((await probe("https://x/a.jpg", async () => resp("", "image/jpeg", 200, { len: "500" }))).ok, false);
  assert.equal((await probe("https://x/a", async () => resp("", "text/html"))).ok, false);
  assert.equal((await probe("https://x/a.svg", async () => resp("", "image/svg+xml"))).ok, false);
  assert.equal((await probe("https://x/a.jpg", async () => resp("", "image/webp"))).ok, true);
});
