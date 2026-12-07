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
 const priceStr = p => p == null ? "" : (w.currency && w.currency !== "USD" ? w.currency + " " : "$") + Number(p).toLocaleString() + (w.currency && w.currency !== "USD" && w.fx ? " ($" + Math.round(p * w.fx).toLocaleString() + ")" : "");
 let cur = 0;
 // Pick colourway i: picture, name, price, maker link, and the specs that differ for it (dial material, colour...).
 function show(i, remember) {
  const v = vs[i]; if (!v) return;
  cur = i;
  document.querySelectorAll(".vs .sw").forEach(x => { const on = +x.dataset.v === i; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on ? "true" : "false") });
  const m = $("mainImg"); if (m && img(v)) m.src = img(v);
  if ($("vn")) $("vn").textContent = v.name + (v.available === false ? " · sold out" : "");
  if ($("price")) $("price").textContent = priceStr(v.price ?? w.price);
  const mk = $("makerLink"); if (mk) mk.href = v.url || w.url;
  const vw = WC.vview(w, i);
  document.querySelectorAll("[data-k]").forEach(el => { if (el.tagName === "TD" || el.tagName === "DD") el.innerHTML = WC.cell(vw, el.dataset.k) });
  if (remember && v.s) { const u = new URL(location.href); if (i) u.searchParams.set("v", v.s); else u.searchParams.delete("v"); history.replaceState(null, "", u) }
 }
 document.querySelectorAll(".vs .sw").forEach(btn => btn.addEventListener("click", () => show(+btn.dataset.v, true)));
 const want = WC.vindex(w, new URLSearchParams(location.search).get("v"));
 if (want > 0) { show(want, false); const b = document.querySelector(`.vs .sw[data-v="${want}"]`); if (b && b.scrollIntoView) b.scrollIntoView({block: "nearest", inline: "nearest"}) }
 WC.applyOverrides([w]).then(() => {
  if (!WC.corrected(w)) return;
  const h = document.querySelector("header.wh h1, main.watch h1");
  if (h && !document.querySelector(".cbadge")) h.insertAdjacentHTML("afterend", WC.correctedBadge(w));
  const vw = WC.vview(w, cur);
  document.querySelectorAll("td[data-k],dd[data-k]").forEach(td => { td.innerHTML = WC.cell(vw, td.dataset.k) });
 });
})();
