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
 const priceStr = p => p == null ? "" : (w.currency && w.currency !== "USD" ? w.currency + " " : "$") + Number(p).toLocaleString();
 document.querySelectorAll(".vs .sw").forEach(btn => btn.addEventListener("click", () => {
  const v = vs[+btn.dataset.v]; if (!v) return;
  document.querySelectorAll(".vs .sw").forEach(x => { const on = x === btn; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on ? "true" : "false") });
  const m = $("mainImg"); if (m && img(v)) m.src = img(v);
  if ($("vn")) $("vn").textContent = v.name + (v.available === false ? " · sold out" : "");
  if ($("price")) $("price").textContent = priceStr(v.price ?? w.price);
 }));
 WC.applyOverrides([w]).then(() => {
  if (!Object.values(w.src || {}).includes("community")) return;
  document.querySelectorAll("td[data-k]").forEach(td => { td.innerHTML = WC.cell(w, td.dataset.k) });
 });
})();
