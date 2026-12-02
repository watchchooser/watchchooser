import { FIELD_TYPES, parseValue, json, sha256, sniff, isHttpUrl } from "../../lib/server.js";

const MAX_FILE = 5 * 1024 * 1024;
const PER_DAY = 30;            // submissions per visitor per 24 h

export async function onRequestPost({ request, env }) {
  if (!env.DB) return json({ error: "Corrections are not set up yet (no database bound)." }, 503);
  let form;
  try { form = await request.formData() } catch { return json({ error: "Expected a form submission." }, 400) }
  const get = k => (form.get(k) ?? "").toString().trim();
  if (get("website")) return json({ ok: true });                 // honeypot: bots fill every field

  const ip = request.headers.get("CF-Connecting-IP") || "";
  if (env.TURNSTILE_SECRET) {
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
      method: "POST", body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: get("cf-turnstile-response"), remoteip: ip }),
    }).then(r => r.json()).catch(() => ({ success: false }));
    if (!r.success) return json({ error: "Please complete the verification check and try again." }, 400);
  }

  const watch_id = get("watch_id"), field = get("field"), state = get("state") || "value";
  if (!/^[\w%.:/-]{6,600}$/.test(watch_id)) return json({ error: "Unknown watch." }, 400);
  if (!FIELD_TYPES[field]) return json({ error: "Unknown attribute." }, 400);
  if (!["value", "unknown", "na"].includes(state)) return json({ error: "Unknown state." }, 400);
  let value = null;
  if (state === "value") {
    try { value = parseValue(field, get("value")) } catch (e) { return json({ error: e.message }, 400) }
  }
  const source_url = get("source_url");
  if (!isHttpUrl(source_url) || source_url.length > 1000) return json({ error: "Add a valid link to your source." }, 400);
  const email = get("email").slice(0, 200);
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return json({ error: "That email address doesn't look right." }, 400);

  const ip_hash = await sha256((env.IP_SALT || "watchchooser") + ip);
  const recent = await env.DB.prepare("SELECT COUNT(*) AS n FROM submissions WHERE ip_hash = ? AND created_at > datetime('now', '-1 day')").bind(ip_hash).first();
  if (recent.n >= PER_DAY) return json({ error: "Thanks for all the help! You've hit today's limit; please try again tomorrow." }, 429);

  let att = { key: null, name: null, type: null, size: null };
  const file = form.get("file");
  if (file && typeof file === "object" && file.size) {
    if (!env.UPLOADS) return json({ error: "File uploads aren't available right now; please send just the link." }, 503);
    if (file.size > MAX_FILE) return json({ error: "That file is over 5 MB." }, 400);
    const bytes = await file.arrayBuffer();
    const type = sniff(bytes);
    if (!type) return json({ error: "Attach a PDF, PNG, JPEG or WebP file." }, 400);
    att = { key: "att-" + crypto.randomUUID(), name: (file.name || "document").slice(0, 120), type, size: file.size };
    await env.UPLOADS.put(att.key, bytes, { metadata: { name: att.name, type } });
  }

  const r = await env.DB.prepare(`INSERT INTO submissions
      (watch_id, watch_url, brand, watch_name, field, current_value, proposed_state, proposed_value, source_url, notes,
       attachment_key, attachment_name, attachment_type, attachment_size, email, ip_hash)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
    .bind(watch_id, get("watch_url").slice(0, 1000), get("brand").slice(0, 200), get("watch_name").slice(0, 300), field,
          get("current").slice(0, 500), state, value == null ? null : JSON.stringify(value), source_url, get("notes").slice(0, 1000) || null,
          att.key, att.name, att.type, att.size, email || null, ip_hash)
    .run();
  return json({ ok: true, id: r.meta.last_row_id }, 201);
}
