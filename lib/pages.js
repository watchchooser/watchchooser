// Information pages the admin can edit in /admin/pages (About, For Brands, ...). The build writes each page's
// original text; an edited version saved in D1 (table site_pages) replaces the page's <main> when it is served.
import { renderMarkdown } from "./news.js";

export const EDITABLE = [
  ["/about/", "About"], ["/for-brands/", "For Brands"], ["/contact/", "Contact"],
  ["/terms/", "Terms of Use"], ["/privacy/", "Privacy Policy"], ["/disclosure/", "Advertising & Affiliate Disclosure"],
];
export const isEditable = p => EDITABLE.some(([x]) => x === p);
export const pagePath = p => (p.endsWith("/") ? p : p + "/");

const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

/** The page's main content from its title and Markdown text. */
export function mainHTML(row) {
  return `<main class="list-page prose"><h1>${esc(row.title)}</h1>${renderMarkdown(row.body)}</main>`;
}

/** Swap the built page's <main> (and its <h1>-based title) for the edited version. */
export function applyEdit(html, row) {
  const i = html.indexOf('<main class="list-page prose">'), j = i < 0 ? -1 : html.indexOf("</main>", i);
  if (i < 0 || j < 0) return null;
  return html.slice(0, i) + mainHTML(row) + html.slice(j + 7);
}

export function cleanPage(p) {
  const title = String(p.title ?? "").trim(), body = String(p.body ?? "").replace(/\r\n?/g, "\n").trim();
  if (title.length < 2 || title.length > 150) throw new Error("The heading needs 2 to 150 characters");
  if (!body || body.length > 100000) throw new Error("The text is empty or too long");
  return { title, body };
}

/** Serve an editable page: the built file, with the saved edit (if any) in place of its main content. */
export async function serveEdited(context, path) {
  const res = await context.next();
  if (context.request.method !== "GET" || res.status !== 200 || !context.env.DB) return res;
  try {
    const row = await context.env.DB.prepare("SELECT title, body FROM site_pages WHERE path = ?").bind(path).first();
    if (!row) return res;
    const out = applyEdit(await res.text(), row);
    if (!out) return res;
    const h = new Headers(res.headers); h.delete("content-length"); h.delete("etag"); h.set("cache-control", "no-cache");
    return new Response(out, { status: 200, headers: h });
  } catch { return res }
}
