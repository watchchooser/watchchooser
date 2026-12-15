/* Monetization: featured (sponsored) brands, affiliate links and ad slots.
 *
 * Settings live in monetize.json; build_site.py writes dist/monetize.js as
 *   window.WCM_CONFIG = {...monetize.json...};  + this file.
 * Nothing shows until monetize.json has real values. Add ?wcmdemo=1 to any URL to preview every slot
 * with placeholders (remembered in this browser; ?wcmdemo=0 turns it off).
 *
 * Used by index.html (featured strip, card badges, grid/sidebar ads, maker links), watch.html,
 * and the static pages from seo_build.py (watch-page maker link + retailer buttons, [data-wcm-ad] slots).
 */
(function () {
 const C = window.WCM_CONFIG || {};
 const F = C.featured || {}, A = C.affiliate || {}, AD = C.ads || {};
 const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

 // ---- demo mode -----------------------------------------------------------------------------------------
 let demo = false;
 try {
  const q = new URLSearchParams(location.search).get("wcmdemo");
  if (q === "1") localStorage.setItem("wcm-demo", "1");
  if (q === "0") localStorage.removeItem("wcm-demo");
  demo = localStorage.getItem("wcm-demo") === "1";
 } catch (e) { demo = /[?&]wcmdemo=1/.test(location.search) }
 // test previews (any host except the live site) always show sponsors, affiliate tags and placeholder ads; ?wcmdemo=0 turns it off
 try { if (!/^(www\.)?watchchooser\.com$|^watchchooser\.pages\.dev$|^(localhost|127\.0\.0\.1)$/.test(location.hostname) && localStorage.getItem("wcm-demo") !== "0") demo = true } catch (e) {}

 // ---- featured brands -----------------------------------------------------------------------------------
 const today = new Date().toISOString().slice(0, 10);
 const live = (F.brands || []).filter(b => b && b.brand && (!b.until || b.until >= today) && (!b.from || b.from <= today));
 let demoBrands = [];                                   // filled from the loaded watches in demo mode
 const featuredEntry = brand => live.find(b => b.brand === brand) || (demo && demoBrands.includes(brand) ? {brand, tagline: "Demo sponsor: your tagline here"} : null);
 const isFeatured = brand => !!featuredEntry(brand);

 // ---- affiliate links -----------------------------------------------------------------------------------
 function fill(tpl, url) {
  let path = url;
  try { const u = new URL(url); path = u.pathname + u.search } catch (e) {}
  return tpl.replace(/\{url_enc\}/g, encodeURIComponent(url)).replace(/\{url\}/g, url).replace(/\{path\}/g, path);
 }
 /** The maker link for a watch: {href, aff} where aff = true when it goes through an affiliate program. */
 function makerUrl(w, override) {
  const url = override || (w && w.url);
  if (!url) return {href: url, aff: false};
  const rule = (A.brands || {})[w.brand] || (demo ? {params: {ref: "DEMO"}} : null);
  if (!rule) return {href: url, aff: false};
  try {
   if (rule.template) return {href: fill(rule.template, url), aff: true};
   if (rule.params) {
    const u = new URL(url);
    Object.entries(rule.params).forEach(([k, v]) => u.searchParams.set(k, v));
    return {href: u.toString(), aff: true};
   }
  } catch (e) {}
  return {href: url, aff: false};
 }
 const relFor = aff => aff ? "sponsored noopener" : "noopener";
 /** Ready-made attributes for an <a> to the maker: href, target and rel. */
 function makerAttrs(w, url) {
  const m = makerUrl(w, url);
  return `href="${esc(m.href)}" target="_blank" rel="${relFor(m.aff)}"` + (m.aff ? ' data-aff="1"' : "");
 }
 const query = w => [w.brand, String(w.name || "").replace(new RegExp("^" + String(w.brand || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*", "i"), "")].join(" ").replace(/\s+/g, " ").trim();
 /** 'Also at' links for a watch: [{name, href}] */
 function retailerLinks(w) {
  return (A.retailers || []).filter(r => (r.enabled || demo) && r.search && (!r.brands || r.brands.includes("*") || r.brands.includes(w.brand)))
   .map(r => {
    let href = r.search.replace(/\{q\}/g, encodeURIComponent(query(w)));
    if (r.wrap && r.enabled) href = fill(r.wrap, href);
    return {name: r.name + (r.enabled ? "" : " (demo)"), href};
   });
 }
 const disclosure = () => A.disclosure || "Some links are affiliate links: if you buy through them we may earn a commission, at no extra cost to you.";
 function buyBlock(w) {
  const rs = retailerLinks(w);
  const aff = makerUrl(w).aff;
  if (!rs.length && !aff) return "";
  return (rs.length ? `<div class="wcm-buy"><span>Also available at</span>${rs.map(r => `<a href="${esc(r.href)}" target="_blank" rel="sponsored noopener">${esc(r.name)} →</a>`).join("")}</div>` : "")
   + `<p class="wcm-disc">${esc(disclosure())} <a href="/disclosure/">Disclosures</a></p>`;
 }

 // ---- ads -----------------------------------------------------------------------------------------------
 const adsOn = !!(AD.client && AD.provider === "adsense");
 const slotOn = name => demo || (adsOn && AD.slots && AD.slots[name]);
 let adsLoaded = false;
 function loadAdsense() {
  if (adsLoaded || !adsOn) return; adsLoaded = true;
  const s = document.createElement("script");
  s.async = true; s.crossOrigin = "anonymous";
  s.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" + encodeURIComponent(AD.client);
  document.head.appendChild(s);
 }
 /** HTML for one ad. kind: 'row' spans the whole results grid. Empty string when the slot is off. */
 function adHTML(name, kind) {
  if (!slotOn(name)) return "";
  const cls = "wcm-ad" + (kind ? " wcm-" + kind : "") + " wcm-" + name;
  if (!adsOn || !AD.slots[name]) return `<div class="${cls} wcm-ph" aria-hidden="true"><span>Ad</span><small>${esc(name)} slot · placeholder</small></div>`;
  return `<div class="${cls}"><span class="wcm-lab">Advertisement</span><ins class="adsbygoogle" style="display:block" data-ad-client="${esc(AD.client)}" data-ad-slot="${esc(AD.slots[name])}" data-ad-format="auto" data-full-width-responsive="true"></ins></div>`;
 }
 // Requests ads for <ins> elements that haven't been filled yet. Debounced so dragging a filter slider
 // doesn't request a new ad on every step.
 let fillTimer = 0;
 function fillAds(delay) {
  if (!adsOn) return;
  clearTimeout(fillTimer);
  fillTimer = setTimeout(() => {
   loadAdsense();
   document.querySelectorAll("ins.adsbygoogle:not([data-wcm-pushed])").forEach(el => {
    el.setAttribute("data-wcm-pushed", "1");
    try { (window.adsbygoogle = window.adsbygoogle || []).push({}) } catch (e) {}
   });
  }, delay == null ? 800 : delay);
 }

 // ---- featured strip (watch finder) ---------------------------------------------------------------------
 const imgOf = w => { const v = (w.variants || [])[0] || {}; return v.image || v.image_url || w.image || w.image_url };
 const abs = s => !s || /^(https?:)?\/\//.test(s) || s.startsWith("/") ? s : "/" + s;
 let order = null;                                       // shuffled once per page view, so sponsors take turns
 function featuredStrip(all, shown) {
  if (demo && !demoBrands.length && all.length) {
   const n = {}; all.forEach(w => { n[w.brand] = (n[w.brand] || 0) + 1 });
   demoBrands = Object.keys(n).sort((a, b) => n[b] - n[a]).slice(0, 3);
  }
  const slots = F.slots || 3;
  const brands = [...new Set([...live.map(b => b.brand), ...(demo ? demoBrands : [])])];
  if (!brands.length) return "";
  if (!order) order = brands.map(b => [Math.random(), b]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
  const pick = [];
  for (const b of order) {
   const ws = shown.filter(w => w.brand === b);
   if (!ws.length) continue;
   const e = featuredEntry(b);
   const w = (e && e.watch && ws.find(x => x.id === e.watch || x.name === e.watch)) || ws[Math.floor(Math.random() * ws.length)];
   pick.push([w, e]);
   if (pick.length >= slots) break;
  }
  if (!pick.length) return "";
  const price = w => w.price == null ? "" : (w.currency && w.currency !== "USD" ? w.currency + " " : "$") + Number(w.price).toLocaleString();
  const link = w => w.p || "/watch.html?id=" + encodeURIComponent(w.id || w.url || "");
  return `<section class="wcm-feat" aria-label="Sponsored watches"><div class="wcm-fh"><span class="wcm-spon">Sponsored</span> Featured brands matching your filters <a href="/advertise/">Feature your brand</a></div><div class="wcm-fg">`
   + pick.map(([w, e]) => {
    const src = abs(imgOf(w));
    const specs = [w.size != null ? w.size + " mm" : "", w.mov || "", price(w)].filter(Boolean).join(" · ");
    return `<article class="wcm-fc"><a class="wcm-fp" href="${esc(link(w))}">${src ? `<img src="${esc(src)}" alt="${esc(w.brand + " " + w.name)}" loading="lazy" onerror="this.remove()">` : ""}</a><div><div class="br">${esc(w.brand)}</div><a class="wcm-fn" href="${esc(link(w))}">${esc(w.name)}</a>`
     + (specs ? `<div class="wcm-fs">${esc(specs)}</div>` : "") + (e && e.tagline ? `<div class="wcm-ft">${esc(e.tagline)}</div>` : "") + "</div></article>";
   }).join("") + "</div></section>";
 }
 const badge = brand => isFeatured(brand) ? '<span class="wcm-badge" title="Paid placement">Featured</span>' : "";

 // ---- page wiring ---------------------------------------------------------------------------------------
 const CSS = `
.wcm-ad{font:11px system-ui,sans-serif;color:var(--mut);margin:16px 0}.wcm-lab{display:block;text-transform:uppercase;letter-spacing:1px;font-size:10px;margin-bottom:3px}
.wcm-row{grid-column:1/-1;margin:0}.wcm-list{max-width:1068px;margin:16px auto}@media(max-width:1100px){.wcm-list{margin:16px}}
.wcm-ph{border:2px dashed var(--line);border-radius:12px;min-height:110px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;background:repeating-linear-gradient(45deg,transparent,transparent 8px,var(--chip) 8px,var(--chip) 16px)}
.wcm-ph span{font:600 14px system-ui,sans-serif;color:var(--mut)}.wcm-sidebar.wcm-ph{min-height:250px}
@media(max-width:760px){.wcm-sidebar{display:none}}
.wcm-feat{background:var(--card);border:1px solid var(--acc);border-radius:12px;padding:10px 12px;margin-bottom:12px;font:13px system-ui,sans-serif}
.wcm-fh{color:var(--mut);margin-bottom:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}.wcm-fh a{margin-left:auto;color:var(--acc);font-size:12px}
.wcm-spon{background:var(--chip);border-radius:4px;padding:1px 6px;font-size:10px;text-transform:uppercase;letter-spacing:1px;color:var(--ink)}
.wcm-fg{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}
.wcm-fc{display:flex;gap:10px;align-items:center}.wcm-fp{flex:0 0 72px;height:72px;background:var(--chip);border-radius:8px;display:flex;align-items:center;justify-content:center;overflow:hidden}
.wcm-fp img{max-width:100%;max-height:100%;object-fit:contain}.wcm-fc .br{font-size:10px;text-transform:uppercase;letter-spacing:1px;color:var(--acc)}
.wcm-fn{font:600 14px Georgia,serif;color:var(--ink);text-decoration:none}.wcm-fn:hover{text-decoration:underline}.wcm-fs,.wcm-ft{color:var(--mut);font-size:12px}.wcm-ft{font-style:italic}
.wcm-badge{display:inline-block;margin-left:6px;background:var(--acc);color:#fff;border-radius:4px;padding:0 5px;font-size:9px;letter-spacing:1px;vertical-align:1px}
.wcm-buy{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;margin-top:10px;font:600 14px system-ui,sans-serif}.wcm-buy span{font-weight:400;color:var(--mut);font-size:13px}.wcm-buy a{color:var(--acc);text-decoration:none}.wcm-buy a:hover{text-decoration:underline}
.wcm-disc{font:11px system-ui,sans-serif;color:var(--mut);margin:6px 0 0}.wcm-disc a{color:var(--mut)}
.wcm-demo{position:sticky;top:0;z-index:50;background:#2b5d8a;color:#fff;font:12px system-ui,sans-serif;padding:5px 12px;text-align:center}.wcm-demo a{color:#fff;font-weight:600;margin-left:8px}`;

 function mount() {
  const st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
  if (demo) {
   const bar = document.createElement("div");
   bar.className = "wcm-demo";
   bar.innerHTML = 'Monetization preview: sponsored brands, affiliate links and ads are placeholders. <a href="?wcmdemo=0">Turn off</a>';
   document.body.prepend(bar);
  }
  document.querySelectorAll("[data-wcm-ad]").forEach(el => { el.outerHTML = adHTML(el.dataset.wcmAd) || "" });
  // static watch page: affiliate maker link + 'Also at' retailers
  const data = document.getElementById("wdata");
  if (data) {
   let w = null; try { w = JSON.parse(data.textContent) } catch (e) {}
   const a = document.querySelector("a.maker");
   if (w && a) {
    const m = makerUrl(w);
    a.href = m.href; a.rel = relFor(m.aff);
    const b = buyBlock(w);
    if (b) a.insertAdjacentHTML("afterend", b);
   }
  }
  fillAds(0);
 }
 if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();

 window.WCM = {demo, isFeatured, featuredEntry, badge, featuredStrip, makerUrl, makerAttrs, retailerLinks, buyBlock, adHTML, fillAds, gridEvery: AD.grid_every || 12, slotOn};
})();
