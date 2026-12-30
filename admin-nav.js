/* Shared chrome for every /admin page: Material Design 2 (Google style) top app bar + navigation drawer + stylesheet.
   Built from this one list so the pages can't drift apart. Items with a #hash open that tab on the page
   (admin.html and admin-news.html read location.hash). The look of the page bodies comes from /admin/m2.css. */
(function () {
  var I = {
    edit: "M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 000-1.41l-2.34-2.34a1 1 0 00-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z",
    list: "M3 13h2v-2H3v2zm0 4h2v-2H3v2zm0-8h2V7H3v2zm4 4h14v-2H7v2zm0 4h14v-2H7v2zM7 7v2h14V7H7z",
    check: "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z",
    spark: "M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19l-2.75-1.25L19 15z",
    news: "M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-5 14H7v-2h7v2zm3-4H7v-2h10v2zm0-4H7V7h10v2z",
    doc: "M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z",
    image: "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z",
    store: "M20 2H4c-1 0-2 .9-2 2v3.01c0 .72.43 1.34 1 1.69V20c0 1.1 1.1 2 2 2h14c.9 0 2-.9 2-2V8.7c.57-.35 1-.97 1-1.69V4c0-1.1-1-2-2-2zm-5 12H9v-2h6v2zm5-7H4V4h16v3z",
    flag: "M14.4 6L14 4H5v17h2v-7h5.6l.4 2h7V6z",
    out: "M19 19H5V5h7V3H5a2 2 0 00-2 2v14a2 2 0 002 2h14c1.1 0 2-.9 2-2v-7h-2v7zM14 3v2h3.59l-9.83 9.83 1.41 1.41L19 6.41V10h2V3h-7z",
    menu: "M3 18h18v-2H3v2zm0-5h18v-2H3v2zm0-7v2h18V6H3z"
  };
  // [label, href, page path, hashes that select it (null = any), icon, group]
  var ITEMS = [
    ["Corrections", "/admin#pending", "/admin", ["pending", "approved", "rejected", "live"], "edit", "Review"],
    ["Listings", "/admin#listings", "/admin", ["listings", "decided"], "list", "Review"],
    ["Flagged by me", "/admin/flags", "/admin/flags", null, "flag", "Review"],
    ["AI suggestions", "/admin/ai", "/admin/ai", null, "spark", "Review"],
    ["Data quality", "/admin#quality", "/admin", ["quality"], "check", "Review"],
    ["News", "/admin/news#proposed", "/admin/news", null, "news", "Content"],
    ["Pages", "/admin/pages", "/admin/pages", null, "doc", "Content"],
    ["Pictures", "/admin/pictures", "/admin/pictures", null, "image", "Content"],
    ["Stock", "/admin/stock", "/admin/stock", null, "store", "Content"],
    ["Monetization preview", "https://monetization.watchchooser.pages.dev/?wcmdemo=1", "/__none", null, "out", "Links"],
    ["View site", "/", "/__none", null, "out", "Links"]
  ];
  function svg(k) { return '<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path d="' + I[k] + '"/></svg>'; }
  function path() { return location.pathname.replace(/\.html$/, "").replace(/\/+$/, "") || "/"; }
  function close() { document.body.classList.remove("m2-open"); }
  function build() {
    var p = path(), h = location.hash.slice(1) || (p === "/admin" ? "listings" : ""), cur = null;   // /admin opens on Listings
    ITEMS.forEach(function (it) { if (!cur && it[2] === p && (!it[3] || it[3].indexOf(h) >= 0)) cur = it; });
    if (!cur) ITEMS.forEach(function (it) { if (!cur && it[2] === p) cur = it; });
    var bar = document.getElementById("adminbar");
    if (!bar) {
      var th = document.querySelector('link[href$="theme.css"]'); if (th) th.remove();   // the public navy-and-gold brand theme does not belong in the admin
      var lk = document.createElement("link");
      var lk = document.createElement("link"); lk.rel = "stylesheet"; lk.href = "/admin/m2.css"; document.head.appendChild(lk);   // after the page's own <style>, so it wins
      document.body.classList.add("m2");
      bar = document.createElement("div"); bar.id = "adminbar"; bar.className = "m2-bar";
      document.body.insertBefore(bar, document.body.firstChild);
      var dr = document.createElement("div"); dr.id = "admindrawer"; dr.className = "m2-drawer"; dr.setAttribute("role", "navigation"); dr.setAttribute("aria-label", "Admin");
      var sc = document.createElement("div"); sc.className = "m2-scrim"; sc.onclick = close;
      document.body.insertBefore(sc, bar.nextSibling); document.body.insertBefore(dr, bar.nextSibling);
      document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
      dr.addEventListener("click", function (e) { if (e.target.closest("a")) close(); });
    }
    bar.innerHTML = '<button type="button" class="m2-icon m2-burger" aria-label="Menu">' + svg("menu") + "</button>" +
      '<span class="m2-brand">WatchChooser <b>Admin</b></span><span class="m2-title">' + (cur ? cur[0] : "") + '</span><span class="m2-sp"></span>' +
      '<a class="m2-site" href="/">View site</a>';
    bar.querySelector(".m2-burger").onclick = function () { document.body.classList.toggle("m2-open"); };
    var last = "", html = "";
    ITEMS.forEach(function (it) {
      if (it[5] !== last) { last = it[5]; html += '<div class="m2-grp">' + last + "</div>"; }
      html += '<a href="' + it[1] + '"' + (it[4] === "out" ? ' target="_blank" rel="noopener"' : "") + (it === cur ? ' aria-current="page"' : "") + ">" + svg(it[4]) + "<span>" + it[0] + "</span></a>";
    });
    document.getElementById("admindrawer").innerHTML = html;
  }
  build();
  window.addEventListener("hashchange", build);
  window.adminNavRefresh = build;
})();
