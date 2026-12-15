import { hasBasic } from "../lib/server.js";
import { isEditable, serveEdited } from "../lib/pages.js";

// 1. Admin pages and admin API always need the admin login
//    (ADMIN_USER / ADMIN_PASS; until those are set, the preview login BASIC_AUTH_USER / BASIC_AUTH_PASS is used).
// 2. Everything else needs the preview login only while BASIC_AUTH_USER / BASIC_AUTH_PASS are set.
//    Delete those two variables to open the site to the public; the admin area stays protected.
export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url), path = url.pathname;
  // the free Cloudflare address is only a second door to the same site: send it to the real domain (one address for Google and for logins)
  if (url.hostname === "watchchooser.pages.dev") return Response.redirect("https://watchchooser.com" + path + url.search, 301);
  // Branch previews (e.g. monetization.watchchooser.pages.dev) are test copies: the whole site needs the admin login.
  const LIVE = ["watchchooser.com", "www.watchchooser.com", "watchchooser.pages.dev", "localhost", "127.0.0.1"];
  const isPreview = !LIVE.includes(url.hostname);
  const isAdmin = path === "/admin" || path.startsWith("/admin.") || path.startsWith("/admin/") || path.startsWith("/api/admin/");
  const adminUser = env.ADMIN_USER || env.BASIC_AUTH_USER, adminPass = env.ADMIN_PASS || env.BASIC_AUTH_PASS;
  const isAdminLogin = hasBasic(request, adminUser, adminPass);

  // the deploy build reads the admin's decisions from here without a login
  if (!isPreview && path === "/api/overrides" && request.method === "GET") return context.next();
  // the news task posts its proposed articles here with its own token (functions/api/news-ingest.js)
  if (!isPreview && path === "/api/news-ingest" && request.method === "POST") return context.next();

  if (isAdmin || isPreview) {
    if (!adminUser || !adminPass) return new Response("Admin login is not configured (set ADMIN_USER and ADMIN_PASS).", { status: 503 });
    if (isAdminLogin) return isPreview ? noindex(await context.next()) : context.next();
    return challenge(isPreview ? "Watch Chooser test preview (admin)" : "Watch Chooser admin");
  }
  // pages edited in /admin/pages are served with the saved text
  const pass = () => (isEditable(path) ? serveEdited(context, path) : context.next());
  if (!env.BASIC_AUTH_USER || !env.BASIC_AUTH_PASS || isAdminLogin) return pass();   // the admin login opens the whole site
  if (hasBasic(request, env.BASIC_AUTH_USER, env.BASIC_AUTH_PASS)) return pass();
  return challenge("Watch Chooser (private preview)");
}

const noindex = res => { const r = new Response(res.body, res); r.headers.set("X-Robots-Tag", "noindex, nofollow"); r.headers.set("cache-control", "private, no-store"); return r; };
const challenge = realm => new Response("Authentication required", {
  status: 401, headers: { "WWW-Authenticate": `Basic realm="${realm}"`, "cache-control": "no-store" },
});
