/* Google Analytics 4, loaded only after the visitor says yes. Choice kept in localStorage ("wc-consent"). */
(function () {
  var ID = "G-D1VY34BYBE", KEY = "wc-consent";
  function get() { try { return localStorage.getItem(KEY) } catch (e) { return null } }
  function set(v) { try { localStorage.setItem(KEY, v) } catch (e) {} }
  function load() {
    if (window.__wcGA) return; window.__wcGA = 1;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments) };
    gtag("js", new Date()); gtag("config", ID, { anonymize_ip: true });
    var s = document.createElement("script"); s.async = true; s.src = "https://www.googletagmanager.com/gtag/js?id=" + ID; document.head.appendChild(s);
  }
  function close() { var b = document.getElementById("wc-consent"); if (b) b.remove() }
  function ask() {
    if (document.getElementById("wc-consent")) return;
    var b = document.createElement("div"); b.id = "wc-consent"; b.setAttribute("role", "dialog"); b.setAttribute("aria-label", "Analytics choice");
    b.style.cssText = "position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;max-width:560px;margin:0 auto;background:#0f1b33;color:#f2f4f8;border:1px solid #c9a24a;border-radius:10px;padding:14px 16px;font:14px/1.45 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.4)";
    b.innerHTML = '<p style="margin:0 0 10px">May we use Google Analytics to count visits and see which pages are useful? It sets cookies. This choice covers analytics only. <a href="/privacy/" style="color:#e3c378">Privacy</a></p>' +
      '<button type="button" id="wc-yes" style="background:#c9a24a;color:#0f1b33;border:0;border-radius:6px;padding:8px 16px;font:600 14px system-ui;cursor:pointer;margin-right:8px">Accept</button>' +
      '<button type="button" id="wc-no" style="background:transparent;color:#f2f4f8;border:1px solid #8a93a6;border-radius:6px;padding:8px 16px;font:14px system-ui;cursor:pointer">Decline</button>';
    document.body.appendChild(b);
    document.getElementById("wc-yes").onclick = function () { set("yes"); close(); load() };
    document.getElementById("wc-no").onclick = function () { set("no"); close() };
  }
  window.wcConsentReset = function () { set(""); ask() };   // used by the "change your choice" button on the privacy page
  try {                                                    // the admin's Flag buttons: only in a browser where /admin/flags switched them on
    if (localStorage.getItem("wc-admin") === "1" && !/^\/admin/.test(location.pathname)) { var f = document.createElement("script"); f.src = "/flag.js"; document.head.appendChild(f) }
  } catch (e) {}
  function dead(i) { if (i.closest && i.closest(".pic,.bigpic,.tpic") && i.getAttribute("src") !== "/favicon.svg") { i.removeAttribute("srcset"); i.src = "/favicon.svg"; i.className += " nopic" } }
  document.addEventListener("error", function (e) { if (e.target && e.target.tagName === "IMG") dead(e.target) }, true);     // a picture that doesn't load: our logo
  document.addEventListener("DOMContentLoaded", function () { document.querySelectorAll("img").forEach(function (i) { if (i.complete && i.src && !i.naturalWidth && i.loading !== "lazy") dead(i) }) });
  var c = get();
  if (c === "yes") load();
  else if (!c && !navigator.globalPrivacyControl && navigator.doNotTrack !== "1") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ask); else ask();
  }
})();
