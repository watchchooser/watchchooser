// The admin's flags (functions/api/admin/flags.js) against a real SQLite database with the real schema.sql, and the login in front of them.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import * as api from "../functions/api/admin/flags.js";
import * as listings from "../functions/api/admin/listings.js";
import { onRequest } from "../functions/_middleware.js";
import { cleanFlag } from "../lib/flags.js";

function d1() {
  const db = new DatabaseSync(":memory:");
  db.exec(readFileSync(new URL("../schema.sql", import.meta.url), "utf8"));
  const stmt = (sql, args = []) => ({ bind: (...a) => stmt(sql, a), all: async () => ({ results: db.prepare(sql).all(...args).map(r => ({ ...r })) }), run: async () => db.prepare(sql).run(...args) });
  return { prepare: sql => stmt(sql), batch: async s => Promise.all(s.map(x => x.run())) };
}
const get = async (env, s = "open") => (await api.onRequestGet({ env, request: new Request("https://x.test/api/admin/flags?status=" + s) })).json();
const post = async (env, body, type = "application/json") => { const r = await api.onRequestPost({ env, request: new Request("https://x.test/api/admin/flags", { method: "POST", headers: { "content-type": type }, body: JSON.stringify(body) }) }); return { status: r.status, ...(await r.json()) } };
const flag = { action: "add", watch_id: "82fe7958d1cb", reason: "picture", note: " shows  a box ", path: "/brands/vortic/x/", brand: "Vortic", name: "X", url: "https://v.test/x", image: "https://v.test/x.jpg" };

test("a flag is saved, updated instead of doubled, settled and reopened", async () => {
  const env = { DB: d1() };
  assert.equal((await post(env, flag)).status, 200);
  await post(env, { ...flag, reason: "spec", note: "size" });
  let q = await get(env);
  assert.equal(q.flags.length, 1); assert.equal(q.flags[0].reason, "spec"); assert.deepEqual(q.counts, { open: 1 });
  const id = q.flags[0].id;
  await post(env, { action: "status", ids: [id], status: "done", outcome: "Picture changed" });
  assert.equal((await get(env)).flags.length, 0); assert.equal((await get(env, "done")).flags[0].outcome, "Picture changed");
  await post(env, flag);                                                                    // flagged again later: a new entry
  assert.equal((await post(env, { action: "status", ids: [id], status: "open" })).status, 409);
  assert.equal((await get(env)).flags.length, 1);
});
test("bad flags are refused", async () => {
  const env = { DB: d1() };
  for (const b of [{ ...flag, watch_id: "x" }, { ...flag, reason: "toString" }, { action: "nope" }, { action: "status", ids: [], status: "done" }, { action: "status", ids: [1], status: "gone" }]) assert.equal((await post(env, b)).status, 400);
  assert.equal((await post(env, flag, "text/plain")).status, 415);
  const f = cleanFlag({ ...flag, path: "//evil.test/", url: "javascript:alert(1)", image: "data:x" });
  assert.deepEqual([f.path, f.url, f.image, f.note], [null, null, null, "shows a box"]);
});
test("visitors can't read or add flags", async () => {
  const run = auth => onRequest({ env: { ADMIN_USER: "a", ADMIN_PASS: "b" }, next: async () => new Response("in"), request: new Request("https://watchchooser.com/api/admin/flags", { headers: auth ? { Authorization: "Basic " + btoa(auth) } : {} }) });
  assert.equal((await run()).status, 401); assert.equal((await run("a:wrong")).status, 401); assert.equal((await run("a:b")).status, 200);
});
test("hiding a flagged watch keeps its name, so it can be found and undone in Listings", async () => {
  const env = { DB: d1(), ASSETS: { fetch: async () => new Response("[]") } }, url = "https://x.test/api/admin/listings";
  await listings.onRequestPost({ env, request: new Request(url, { method: "POST", body: JSON.stringify({ id: flag.watch_id, decision: "removed", brand: "Vortic", name: "X", reason: "Flagged by me: Not a watch" }) }) });
  const { decided } = await (await listings.onRequestGet({ env, request: new Request(url) })).json();
  assert.deepEqual([decided[0].brand, decided[0].name, decided[0].reason, decided[0].decision], ["Vortic", "X", "Flagged by me: Not a watch", "removed"]);
});
