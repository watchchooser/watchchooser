import { hasBasic } from "../lib/server.js";
import { isEditable, serveEdited } from "../lib/pages.js";

// 1. Admin pages and admin API always need the admin login
//    (ADMIN_USER / ADMIN_PASS; until those are set, the preview login BASIC_AUTH_USER / BASIC_AUTH_PASS is used).
// 2. Everything else needs the preview login only while BASIC_AUTH_USER / BASIC_AUTH_PASS are set.
//    Delete those two variables to open the site to the public; the admin area stays protected.
export async function onRequest(context) {
  const { request, env } = context;
  const path = new URL(request.url).pathname;
  const isAdmin = path === "/admin" || path.startsWith("/admin.") || path.startsWith("/admin/") || path.startsWith("/api/admin/");
  const adminUser = env.ADMIN_USER || env.BASIC_AUTH_USER, adminPass = env.ADMIN_PASS || env.BASIC_AUTH_PASS;
  const isAdminLogin = hasBasic(request, adminUser, adminPass);

  // the deploy build reads the admin's decisions from here without a login
  if (path === "/api/overrides" && request.method === "GET") return context.next();
  // the news task posts its proposed articles here with its own token (functions/api/news-ingest.js)
  if (path === "/api/news-ingest" && request.method === "POST") return context.next();

  if (isAdmin) {
    if (!adminUser || !adminPass) return new Response("Admin login is not configured (set ADMIN_USER and ADMIN_PASS).", { status: 503 });
    if (isAdminLogin) return context.next();
    return challenge("Watch Chooser admin");
  }
  // pages edited in /admin/pages are served with the saved text
  const pass = () => (isEditable(path) ? serveEdited(context, path) : context.next());
  if (!env.BASIC_AUTH_USER || !env.BASIC_AUTH_PASS || isAdminLogin) return pass();   // the admin login opens the whole site
  if (hasBasic(request, env.BASIC_AUTH_USER, env.BASIC_AUTH_PASS)) return pass();
  return challenge("Watch Chooser (private preview)");
}

const challenge = realm => new Response("Authentication required", {
  status: 401, headers: { "WWW-Authenticate": `Basic realm="${realm}"`, "cache-control": "no-store" },
});
