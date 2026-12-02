import { json } from "../../lib/server.js";
// Public settings the browser needs. TURNSTILE_SITE_KEY is optional; without it the form has no bot check.
export const onRequestGet = ({ env }) => json({ turnstileSiteKey: env.TURNSTILE_SITE_KEY || null }, 200, { "cache-control": "public, max-age=300" });
