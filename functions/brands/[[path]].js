// Watch pages that don't fit in Cloudflare Pages' 20,000-file limit (free plan) are built ahead of time like every
// other page, but stored in data shards (_wdata/<k>.txt, written by seo_build.build_shards) instead of one file each.
// A request under /brands/ is answered by the static file when there is one; otherwise the page comes from its shard.
let meta = null;
const shards = new Map();

// 32-bit FNV-1a over UTF-16 code units: the same number seo_build.fnv1a computes.
function fnv1a(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h;
}

async function asset(env, url, path, asText) {
  const r = await env.ASSETS.fetch(new URL(path, url));
  if (!r.ok) return null;
  return asText ? r.text() : r.json();
}

// Shard = one line of JSON {path: [start, length] or "new url"}, then the pages' HTML back to back (see seo_build.build_shards).
// A string entry is an old address (a colourway that now lives on its watch's page) beyond _redirects' 2,000-line cap.
function openShard(text) {
  const nl = text.indexOf("\n");
  return { index: JSON.parse(text.slice(0, nl)), body: text.slice(nl + 1) };
}

export async function onRequestGet(context) {
  const res = await context.next();                        // the static page, if this watch has one
  if (res.status !== 404) return res;
  const { request, env } = context;
  const url = new URL(request.url);
  let path = decodeURIComponent(url.pathname);
  if (!path.endsWith("/")) path += "/";
  try {
    if (!meta) meta = await asset(env, url, "/_wdata/meta.json");
    if (!meta || !meta.n) return res;
    const k = fnv1a(path) % meta.n;
    let shard = shards.get(k);
    if (!shard) {
      const text = await asset(env, url, `/_wdata/${k}.txt`, true);
      if (!text) return res;
      shard = openShard(text);
      if (shards.size >= 24) shards.clear();               // keep the isolate's memory small
      shards.set(k, shard);
    }
    const at = shard.index[path];
    if (!at) return res;
    if (typeof at === "string") return Response.redirect(url.origin + at, 301);
    const html = shard.body.substr(at[0], at[1]);
    if (!url.pathname.endsWith("/")) return Response.redirect(url.origin + url.pathname + "/" + url.search, 301);
    return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=600" } });
  } catch (e) {
    return res;
  }
}
