/* Progressive enhancement for the static watch pages (/brands/<brand>/<model>/).
 * The page is complete without JavaScript; this adds compare, "suggest a correction", variant switching,
 * and lays approved community corrections (made after the page was built) over the spec table. */
(function () {
 const el = document.getElementById("wdata");
 if (!el || !window.WC) return;
 const w = JSON.parse(el.textContent);
 const $ = id => document.getElementById(id);
 const cb = $("cmpBtn");
 if (cb) {
  const sync = () => { const on = WC.cmpGet().includes(w.id); cb.setAttribute("aria-pressed", on); cb.textContent = on ? "✓ In compare list" : "+ Add to compare" };
  sync(); document.addEventListener("compare-change", sync); cb.onclick = () => WC.cmpToggle(w.id, w); cb.hidden = false;
 }
 const fb = $("fixBtn"); if (fb) { fb.hidden = false; fb.onclick = () => WC.openCorrection(w) }
 document.querySelectorAll(".ed").forEach(b => { b.hidden = false; b.onclick = () => WC.openCorrection(w, b.dataset.k) });
 WC.mountTray([w]);
 const vs = w.variants || [];
 const img = v => v.image ? "/" + v.image.replace(/^\//, "") : v.image_url || (w.image ? "/" + w.image.replace(/^\//, "") : w.image_url);
 const ranged = new Set(vs.map(v => v.price).filter(Boolean)).size > 1;
 let cur = 0;
 const link = v => v.url || w.url;
 const preload = i => { const v = vs[i]; if (v && img(v)) new Image().src = img(v) };
 let car = {sync() {}};
 // Pick colourway i: picture, name, price, maker link, and the specs that differ for it (dial material, colour...).
 function show(i, remember) {
  const v = vs[i]; if (!v) return;
  cur = i;
  document.querySelectorAll(".vs .sw").forEach(x => { const on = +x.dataset.v === i; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on ? "true" : "false") });
  const m = $("mainImg"); if (m) { m.src = img(v) || "/favicon.svg"; m.classList.toggle("nopic", !img(v)); m.alt = w.brand + " " + v.name }
  const cl = $("carLink"); if (cl) cl.href = link(v);
  car.sync(i); preload((i + 1) % vs.length); preload((i - 1 + vs.length) % vs.length);
  if ($("vn")) $("vn").innerHTML = WC.esc(v.name + (ranged && v.price ? " · " + WC.money(w, v.price) : "")) + (v.available === false ? ' · <span class="so">Sold out</span>' : "");
  const mk = $("makerLink"); if (mk) mk.href = link(v);
  const vw = WC.vview(w, i);
  document.querySelectorAll("[data-k]").forEach(el => { if (el.tagName === "TD" || el.tagName === "DD") el.innerHTML = WC.cell(vw, el.dataset.k) });
  if (remember && v.s) { const u = new URL(location.href); if (i) u.searchParams.set("v", v.s); else u.searchParams.delete("v"); history.replaceState(null, "", u) }
 }
 document.querySelectorAll(".vs .sw").forEach(btn => btn.addEventListener("click", () => show(+btn.dataset.v, true)));
 car = WC.carousel($("car"), vs.length, () => cur, (i, user) => { show(i, true); if (user) { const b = document.querySelector(`.vs .sw[data-v="${i}"]`); if (b && b.scrollIntoView) b.scrollIntoView({block: "nearest", inline: "nearest"}) } });
 car.sync(0);
 const want = WC.vindex(w, new URLSearchParams(location.search).get("v"));
 if (want > 0) { show(want, false); const b = document.querySelector(`.vs .sw[data-v="${want}"]`); if (b && b.scrollIntoView) b.scrollIntoView({block: "nearest", inline: "nearest"}) }
 const before = JSON.stringify(w);
 WC.applyOverrides([w]).then(() => {
  if (JSON.stringify(w) === before) return;                               // nothing corrected on this watch
  const h = document.querySelector("header.wh h1, main.watch h1");      // the badge is for visitors' corrections; every correction shows in the table
  if (h && WC.corrected(w) && !document.querySelector(".cbadge")) h.insertAdjacentHTML("afterend", WC.correctedBadge(w));
  const m = $("mainImg"), src = img(vs[cur] || w) || "/favicon.svg";       // a picture changed since the last build
  if (m && m.getAttribute("src") !== src) { m.src = src; m.classList.toggle("nopic", src === "/favicon.svg") }
  const vw = WC.vview(w, cur);
  document.querySelectorAll("td[data-k],dd[data-k]").forEach(td => { td.innerHTML = WC.cell(vw, td.dataset.k) });
 });
})();
