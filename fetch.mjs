// Saves every published watch's maker page once, privately, on this PC. Resumable: run it again and it skips what it has.
//   node fetch.mjs --pilot        30 pages from 30 sites
//   node fetch.mjs                everything
//   node fetch.mjs --test         checks of the robots.txt reader, no network
// Stops starting new sites once 80 have refused us (a sign the whole connection is being limited).
// Polite: one page at a time per site, 15 s apart, robots.txt obeyed; a site that blocks us is left alone at once.
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import { fileURLToPath } from 'node:url';
const DIR = path.dirname(fileURLToPath(import.meta.url)), PAGES = path.join(DIR, 'pages'), FEEDS = path.join(DIR, 'feeds'), LOG = path.join(DIR, 'log.jsonl');
const UA = JSON.parse(fs.readFileSync(path.join(DIR, 'config.json'))).userAgent;
const GAP = 15000, WORKERS = 40, BLOCK = new Set([401, 403, 429, 503]);
const CHALLENGE = /just a moment|cf-chl|attention required|px-captcha|datadome|checking your browser|pardon our interruption|access denied/i;
const sleep = ms => new Promise(r => setTimeout(r, ms));

export function robots(txt) {            // -> path => allowed? (longest matching rule wins; Allow wins a tie)
  const groups = []; let cur = null, inRules = true;
  for (const raw of txt.split(/\r?\n/)) {
    const m = raw.replace(/#.*/, '').match(/^\s*([a-z-]+)\s*:\s*(.*?)\s*$/i); if (!m) continue;
    const k = m[1].toLowerCase(), v = m[2];
    if (k === 'user-agent') { if (inRules) { cur = { agents: [], rules: [], delay: 0 }; groups.push(cur); inRules = false; } cur.agents.push(v.toLowerCase()); }
    else if (cur && (k === 'allow' || k === 'disallow')) { inRules = true; if (v) cur.rules.push([k === 'allow', v]); }
    else if (cur && k === 'crawl-delay') { inRules = true; cur.delay = Number(v) || 0; }
  }
  const me = UA.toLowerCase(), named = groups.filter(g => g.agents.some(a => a !== '*' && a && me.includes(a)));
  const use = named.length ? named : groups.filter(g => g.agents.includes('*'));
  const rules = use.flatMap(g => g.rules).map(([ok, p]) => [ok, p.length, new RegExp('^' + p.replace(/[.+?^{}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\$(?!$)/g, '\\$'))]);
  const f = p => { let best = [true, -1]; for (const [ok, n, re] of rules) if (re.test(p) && (n > best[1] || (n === best[1] && ok))) best = [ok, n]; return best[0]; };
  f.delay = Math.max(0, ...use.map(g => g.delay)) * 1000; return f;
}

async function get(url) {
  const r = await fetch(url, { headers: { 'User-Agent': UA, 'Accept-Language': 'en' }, signal: AbortSignal.timeout(30000) });
  return { status: r.status, url: r.url, type: r.headers.get('content-type') || '', body: Buffer.from(await r.arrayBuffer()) };
}
const save = (file, buf) => { fs.writeFileSync(file + '.tmp', zlib.gzipSync(buf)); fs.renameSync(file + '.tmp', file); };
const log = o => fs.appendFileSync(LOG, JSON.stringify({ at: new Date().toISOString(), ...o }) + '\n');

async function site(host, list, stats) {
  const blocked = (status, why) => { log({ host, blocked: status, why }); stats.blocked.push(`${host} ${status}`); };
  const origin = new URL(list[0].url).origin; let ok = () => true, gap = GAP;
  try { const r = await get(origin + '/robots.txt');
    if (r.status === 429 || r.status >= 500) return blocked(r.status, 'robots.txt unavailable');
    if (r.status === 200 && !/^\s*</.test(r.body.toString('utf8', 0, 200))) { ok = robots(r.body.toString('utf8')); gap = Math.max(GAP, ok.delay); }
  } catch (e) { log({ host, error: 'robots ' + String(e.cause?.code || e.message) }); stats.failed += list.length; return; }
  // Shopify: the shop's own product feed holds clean product text (no menus) for up to 250 products a request
  const feed = path.join(FEEDS, host + '.json.gz');
  if (list.some(w => /\/products\//.test(w.url)) && !fs.existsSync(feed) && ok('/products.json')) {
    const all = []; let complete = false;
    for (let p = 1; p <= 60; p++) { await sleep(gap);
      let r; try { r = await get(`${origin}/products.json?limit=250&page=${p}`); } catch { break; }
      if (BLOCK.has(r.status)) return blocked(r.status, 'feed');
      let got; try { got = JSON.parse(r.body).products; } catch { break; }
      if (!Array.isArray(got)) break; all.push(...got); if (got.length < 250) { complete = true; break; } }
    if (all.length) { save(feed, JSON.stringify({ host, at: new Date().toISOString(), complete, products: all })); stats.feeds++; }
  }
  let errors = 0;
  for (const w of list) {
    const file = path.join(PAGES, w.id + '.html.gz'); if (fs.existsSync(file)) continue;
    const u = new URL(w.url); if (!ok(u.pathname + u.search)) { log({ id: w.id, host, skip: 'robots.txt' }); stats.robots++; continue; }
    await sleep(gap);
    try { const r = await get(w.url), text = r.body.toString('utf8');
      if (BLOCK.has(r.status) || (text.length < 20000 && CHALLENGE.test(text.slice(0, 6000)))) return blocked(r.status, 'page');
      if (r.status !== 200) { log({ id: w.id, host, status: r.status }); stats.gone++; continue; }
      save(file, r.body); log({ id: w.id, host, status: 200, bytes: r.body.length, final: r.url === w.url ? undefined : r.url, type: r.type }); stats.saved++; errors = 0;
    } catch (e) { log({ id: w.id, host, error: String(e.cause?.code || e.message) }); stats.failed++; if (++errors >= 5) { log({ host, stopped: '5 errors in a row' }); return; } }
  }
}

function test() {
  const f = robots('User-agent: *\nDisallow: /cart\nDisallow: /*.json$\nAllow: /products.json$\nCrawl-delay: 20\n\nUser-agent: BadBot\nDisallow: /');
  const t = [[f('/products/a'), true], [f('/cart/x'), false], [f('/a.json'), false], [f('/products.json'), true], [f.delay, 20000],
    [robots('User-agent: a\nUser-agent: *\nDisallow: /')('/x'), false], [robots('')('/x'), true], [robots('User-agent: *\nDisallow:')('/x'), true]];
  const bad = t.map(([a, b], i) => a === b ? null : i).filter(x => x !== null); console.log(bad.length ? 'FAILED ' + bad : `${t.length} checks passed`); process.exit(bad.length ? 1 : 0);
}

async function main() {
  if (process.argv.includes('--test')) test();
  for (const d of [PAGES, FEEDS]) fs.mkdirSync(d, { recursive: true });
  const watches = JSON.parse(fs.readFileSync(path.join(DIR, 'watches.json')));       // [{id, url}] from the live site
  const skip = new Set(fs.existsSync(path.join(DIR, 'cooling.json')) ? JSON.parse(fs.readFileSync(path.join(DIR, 'cooling.json'))) : []);
  const by = new Map(); for (const w of watches) { let h; try { h = new URL(w.url).host.toLowerCase(); } catch { continue; } if (!skip.has(h)) by.has(h) ? by.get(h).push(w) : by.set(h, [w]); }
  let sites = [...by].sort((a, b) => b[1].length - a[1].length);                     // biggest first: they set the finishing time
  if (process.argv.includes('--pilot')) { const step = Math.floor(sites.length / 30); sites = sites.filter((_, i) => i % step === 0).slice(0, 30).map(([h, l]) => [h, l.slice(0, 1)]); }
  const stats = { saved: 0, feeds: 0, gone: 0, robots: 0, failed: 0, blocked: [] }, t0 = Date.now(); let next = 0, done = 0;
  const show = () => console.log(`${new Date().toLocaleTimeString()} sites ${done}/${sites.length} ${JSON.stringify({ ...stats, blocked: stats.blocked.length })}`);
  const timer = setInterval(show, 600000);
  await Promise.all(Array.from({ length: WORKERS }, async () => { while (next < sites.length && stats.blocked.length < 80) { const [h, l] = sites[next++]; try { await site(h, l, stats); } catch (e) { log({ host: h, error: String(e) }); } done++; } }));
  clearInterval(timer); show(); console.log('blocked:', stats.blocked.join(', ') || 'none', `| ${Math.round((Date.now() - t0) / 60000)} min`);
}
main();
