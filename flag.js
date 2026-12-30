/* Admin browsing: a Flag button on every watch. analytics.js loads this only in a browser where the admin switched it on in
   /admin/flags (localStorage "wc-admin"). The switch only shows the buttons: saving a flag needs the admin password (/api/admin/*). */
(function () {
  if (window.__wcFlag) return; window.__wcFlag = 1;
  var REASONS = [["picture", "Wrong picture"], ["spec", "Wrong spec"], ["notwatch", "Not a watch"], ["duplicate", "Duplicate"], ["other", "Other"]];
  var done = {}, saved = 0;
  var st = document.createElement("style");
  st.textContent = ".wcflag,.card .wcflag{width:auto;margin:0;position:absolute;top:8px;right:8px;z-index:3;font:600 12px system-ui,sans-serif;padding:6px 10px;min-height:0;border:1px solid #b3261e;border-radius:6px;background:#fff;color:#b3261e;cursor:pointer}"
    + ".wcflag.on{background:#b3261e;color:#fff}.acts .wcflag.inl{position:static;font-size:14px;padding:9px 14px}.card.wcf{position:relative}"
    + "#wcfbar{white-space:nowrap;position:fixed;left:12px;bottom:12px;z-index:60;display:flex;gap:12px;align-items:center;background:#202124;color:#fff;border-radius:8px;padding:8px 12px;font:13px system-ui,sans-serif;box-shadow:0 3px 14px rgba(0,0,0,.35)}"
    + "body.has-tray #wcfbar{bottom:120px}#wcfbar a,#wcfbar button{width:auto;margin:0;color:#aecbfa;background:none;border:0;padding:0;min-height:0;font:inherit;text-decoration:underline;cursor:pointer}"
    + "#wcfdlg{border:0;border-radius:10px;padding:18px;width:min(380px,92vw);font:15px/1.4 system-ui,sans-serif;color:#202124;background:#fff}#wcfdlg::backdrop{background:rgba(0,0,0,.45)}"
    + "#wcfdlg h2{font:600 17px system-ui,sans-serif;margin:0 0 10px;color:#202124}#wcfdlg label{display:block;padding:6px 0;cursor:pointer;color:#202124}#wcfdlg textarea{width:100%;box-sizing:border-box;min-height:64px;margin:8px 0;padding:8px;font:inherit;color:#202124;background:#fff;border:1px solid #9aa0a6;border-radius:6px}"
    + "#wcfdlg .r{display:flex;gap:8px;justify-content:flex-end}#wcfdlg .r button{font:600 14px system-ui,sans-serif;padding:9px 16px;border-radius:6px;border:1px solid #9aa0a6;background:#fff;color:#202124;cursor:pointer}#wcfdlg .r .go{background:#b3261e;border-color:#b3261e;color:#fff}#wcfdlg .e{color:#b3261e;margin:0 0 8px}";
  document.head.appendChild(st);

  function wdata(doc) { var el = doc.getElementById("wdata"); if (!el) return null; try { return JSON.parse(el.textContent) } catch (e) { return null } }
  function fromW(w, path) { return { watch_id: w.id, brand: w.brand, name: w.name, url: w.url, path: path, image: w.image ? "/" + String(w.image).replace(/^\//, "") : w.image_url } }
  function clean(href) { var u = new URL(href, location.href), v = u.searchParams.get("v"), id = u.searchParams.get("id"); return u.pathname + (id ? "?id=" + encodeURIComponent(id) : v ? "?v=" + encodeURIComponent(v) : "") }
  /** What a card shows. Brand and collection cards carry no watch id: read it from the watch's own page. */
  async function info(card) {
    if (!card) { var w = wdata(document); return w && fromW(w, clean(location.href)) }
    var a = card.querySelector("a.nm"), im = card.querySelector(".pic img"), c = card.querySelector("[data-cmp]"), path = clean(a.href);
    if (c) { var br = card.querySelector(".br a"), mk = card.querySelector("a.maker");
      return { watch_id: c.dataset.cmp, brand: br && br.textContent, name: a.textContent, url: mk && mk.href, path: path, image: im && im.getAttribute("src") } }
    var r = await fetch(path); if (!r.ok) throw new Error("Couldn't open that watch's page");
    var d = wdata(new DOMParser().parseFromString(await r.text(), "text/html")); if (!d) throw new Error("Couldn't read that watch's page");
    return fromW(d, path);
  }
  function key(card) { return card ? clean(card.querySelector("a.nm").href).split("?v=")[0] : clean(location.href).split("?v=")[0] }
  function paint(b, on) { b.classList.toggle("on", on); b.textContent = on ? "✓ Flagged" : "⚑ Flag" }
  function open(card, btn) {
    var old = document.getElementById("wcfdlg"); if (old) old.remove();
    var d = document.createElement("dialog"); d.id = "wcfdlg";
    d.innerHTML = '<form method="dialog"><h2></h2>' + REASONS.map(function (r, i) { return '<label><input type="radio" name="r" value="' + r[0] + '"' + (i ? "" : " checked") + "> " + r[1] + "</label>" }).join("")
      + '<textarea maxlength="500" placeholder="Note (optional)" aria-label="Note"></textarea><p class="e" role="alert" hidden></p><div class="r"><button type="button" class="no">Cancel</button><button type="submit" class="go">Save flag</button></div></form>';
    var n = card ? card.querySelector("a.nm") : document.querySelector("h1"); d.querySelector("h2").textContent = "Flag: " + (n ? n.textContent : "this watch");
    document.body.appendChild(d); d.showModal();
    d.querySelector(".no").onclick = function () { d.close() }; d.addEventListener("close", function () { d.remove() });
    d.querySelector("form").onsubmit = async function (e) {
      e.preventDefault(); var go = d.querySelector(".go"), er = d.querySelector(".e"); go.disabled = true; er.hidden = true;
      try {
        var f = await info(card); if (!f) throw new Error("No watch found on this page");
        f.action = "add"; f.reason = d.querySelector("input:checked").value; f.note = d.querySelector("textarea").value;
        var r = await fetch("/api/admin/flags", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(f) });
        if (r.status === 401) throw new Error("Not saved: open the flag queue, enter your admin password, then try again.");
        var j = await r.json().catch(function () { return {} }); if (!r.ok) throw new Error("Not saved: " + (j.error || "error " + r.status));
        var k = key(card); if (!done[k]) { done[k] = 1; saved++ } paint(btn, true); bar(); d.close();
      } catch (x) { er.textContent = x.message || "Not saved"; er.hidden = false; go.disabled = false }
    };
  }
  function button(card) {
    var b = document.createElement("button"); b.type = "button"; b.className = "wcflag" + (card ? "" : " inl"); paint(b, !!done[key(card)]);
    b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); open(card, b) }; return b;
  }
  function scan() {
    document.querySelectorAll("article.card").forEach(function (c) { if (!c.querySelector(".wcflag") && c.querySelector("a.nm")) { c.classList.add("wcf"); c.appendChild(button(c)) } });
    var acts = document.querySelector(".acts"); if (acts && document.getElementById("wdata") && !acts.querySelector(".wcflag")) acts.appendChild(button(null));
  }
  function bar() {
    var b = document.getElementById("wcfbar"); if (!b) { b = document.createElement("div"); b.id = "wcfbar"; document.body.appendChild(b) }
    b.innerHTML = "<span>Admin browsing" + (saved ? " · " + saved + " flagged" : "") + '</span><a href="/admin/flags">Flag queue</a><button type="button">Turn off</button>';
    b.querySelector("button").onclick = function () { try { localStorage.removeItem("wc-admin") } catch (e) {} location.reload() };
  }
  function start() { bar(); scan(); var t; new MutationObserver(function () { clearTimeout(t); t = setTimeout(scan, 60) }).observe(document.body, { childList: true, subtree: true }) }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
