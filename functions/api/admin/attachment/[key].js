// GET /api/admin/attachment/:key  -- a submitter's supporting document, for the reviewer only.
export async function onRequestGet({ env, params }) {
  if (!/^att-[0-9a-f-]{36}$/.test(params.key)) return new Response("Not found", { status: 404 });
  const { value, metadata } = await env.UPLOADS.getWithMetadata(params.key, { type: "arrayBuffer" });
  if (!value) return new Response("Not found", { status: 404 });
  return new Response(value, { headers: {
    "content-type": metadata?.type || "application/octet-stream",
    "content-disposition": `inline; filename="${(metadata?.name || "document").replace(/[^\w.\- ]/g, "_")}"`,
    "x-content-type-options": "nosniff",
    ...(metadata?.type?.startsWith("image/") ? { "content-security-policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox" } : {}),
    "cache-control": "private, no-store",
  } });
}
