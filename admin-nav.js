/* Top navigation shared by every /admin page. Built from this one list so the pages can't drift apart.
   Items with a #hash open that tab on the page (admin.html and admin-news.html read location.hash). */
(function () {
  var ITEMS = [
    ["Corrections", "/admin#pending", "/admin", ["pending", "approved", "rejected", "live"]],
    ["Listings", "/admin#listings", "/admin", ["listings", "decided"]],
    ["Data quality", "/admin#quality", "/admin", ["quality"]],
    ["AI suggestions", "/admin/ai", "/admin/ai", null],
    ["News", "/admin/news#proposed", "/admin/news", null],
    ["Pages", "/admin/pages", "/admin/pages", null],
    ["Pictures", "/admin/pictures", "/admin/pictures", null],
    ["Stock", "/admin/stock", "/admin/stock", null],
    ["Monetization preview ↗", "https://monetization.watchchooser.pages.dev/?wcmdemo=1", "/__none", null]
  ];
  var css = ".adminbar{position:sticky;top:0;z-index:20;background:var(--card,#fff);border-bottom:1px solid var(--line,#e3dfd7);font:14px system-ui,sans-serif}" +
    ".adminbar div{max-width:960px;margin:auto;padding:0 12px;display:flex;align-items:center;gap:2px;overflow-x:auto;white-space:nowrap}" +
    "nav.adminbar a{color:var(--mut,#6b675f);text-decoration:none;padding:12px 12px 10px;border:0;border-bottom:3px solid transparent;border-radius:0;background:none;box-shadow:none;margin:0;font-weight:600}" +
    "nav.adminbar a:hover{background:none;color:var(--ink,#1c1b19)}" +
    "nav.adminbar a[aria-current=page]{background:none;color:var(--acc,#8a5a1f);border-bottom-color:var(--acc,#8a5a1f)}" +
    ".adminbar .sp{flex:1}nav.adminbar a.home{font-weight:400}";
  function path() { return location.pathname.replace(/\.html$/, "").replace(/\/+$/, "") || "/"; }
  function build() {
    var p = path(), h = location.hash.slice(1) || (p === "/admin" ? "listings" : ""), cur = null;   // /admin opens on Listings
    ITEMS.forEach(function (it) { if (!cur && it[2] === p && (!it[3] || it[3].indexOf(h) >= 0)) cur = it; });
    if (!cur) ITEMS.forEach(function (it) { if (!cur && it[2] === p) cur = it; });
    var bar = document.getElementById("adminbar");
    if (!bar) {
      bar = document.createElement("nav"); bar.id = "adminbar"; bar.className = "adminbar"; bar.setAttribute("aria-label", "Admin");
      var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
      document.body.insertBefore(bar, document.body.firstChild);
    }
    bar.innerHTML = "<div>" + ITEMS.map(function (it) {
      return '<a href="' + it[1] + '"' + (it === cur ? ' aria-current="page"' : "") + ">" + it[0] + "</a>";
    }).join("") + '<span class="sp"></span><a class="home" href="/">Site ↗</a></div>';
  }
  build();
  window.addEventListener("hashchange", build);
  window.adminNavRefresh = build;
})();
