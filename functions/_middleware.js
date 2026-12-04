import { hasBasic } from "../lib/server.js";

// 1. Admin pages and admin API always need the admin login
//    (ADMIN_USER / ADMIN_PASS; until those are set, the preview login BASIC_AUTH_USER / BASIC_AUTH_PASS is used).
// 2. The home page needs HOME_USER / HOME_PASS while both are set (delete them to open it again).
// 3. Everything else needs the preview login only while BASIC_AUTH_USER / BASIC_AUTH_PASS are set.
//    Delete those two variables to open the site to the public; the admin area stays protected.
export async function onRequest(context) {
  const { request, env } = context;
  const path = new URL(request.url).pathname;
  const isAdmin = path === "/admin" || path.startsWith("/admin.") || path.startsWith("/admin/") || path.startsWith("/api/admin/");
  const adminUser = env.ADMIN_USER || env.BASIC_AUTH_USER, adminPass = env.ADMIN_PASS || env.BASIC_AUTH_PASS;
  const isAdminLogin = hasBasic(request, adminUser, adminPass);

  if (isAdmin) {
    if (!adminUser || !adminPass) return new Response("Admin login is not configured (set ADMIN_USER and ADMIN_PASS).", { status: 503 });
    if (isAdminLogin) return context.next();
    return challenge("Watch Chooser admin");
  }
  const isHome = path === "/" || path === "/index" || path === "/index.html";
  if (isHome && env.HOME_USER && env.HOME_PASS) {
    if (isAdminLogin || hasBasic(request, env.HOME_USER, env.HOME_PASS)) return context.next();
    return challenge("Watch Chooser");
  }
  if (!env.BASIC_AUTH_USER || !env.BASIC_AUTH_PASS || isAdminLogin) return context.next();   // the admin login opens the whole site
  if (hasBasic(request, env.BASIC_AUTH_USER, env.BASIC_AUTH_PASS)) return context.next();
  return challenge("Watch Chooser (private preview)");
}

const challenge = realm => new Response("Authentication required", {
  status: 401, headers: { "WWW-Authenticate": `Basic realm="${realm}"`, "cache-control": "no-store" },
});
