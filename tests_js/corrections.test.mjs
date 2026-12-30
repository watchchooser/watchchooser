// The correction form and the server must agree: "Men's / women's" was offered but refused ("Unknown attribute", 30 Dec 2026).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { FIELD_TYPES, FIXED, parseValue } from "../lib/server.js";
const window = {}, document = { addEventListener() {}, createElement: () => ({ style: {} }), head: { appendChild() {} }, body: {} };
new Function("window", "document", "localStorage", fs.readFileSync(new URL("../fields.js", import.meta.url), "utf8"))(window, document, { getItem: () => null });
const { FIELDS, CHOICES } = window.WC;

test("the server accepts every attribute the form offers, with the same type", () => {
  for (const f of FIELDS) assert.equal(FIELD_TYPES[f.k], f.type, f.label);
});
test("every value in a dropdown is accepted and kept as it is", () => {
  for (const [k, list] of Object.entries(CHOICES)) for (const v of list) assert.deepEqual(parseValue(k, String(v)), FIELD_TYPES[k] === "list" ? [v] : v, k + " " + v);
  for (const k of Object.keys(FIXED)) assert.deepEqual(CHOICES[k], FIXED[k]);
});
test("fixed attributes take small typing differences and nothing else", () => {
  assert.equal(parseValue("gender", "mens"), "Men's"); assert.equal(parseValue("gender", "Women\u2019s"), "Women's");
  assert.throws(() => parseValue("gender", "Boys"), /Choose one of/);
  assert.throws(() => parseValue("nonsense", "x"), /Unknown attribute/);
});

test("the lists offer the materials watches really have, once each", () => {
  for (const v of ["Wood", "Resin", "Alloy", "Aluminium", "Sapphire", "Stainless steel"]) assert.ok(CHOICES.mat.includes(v), v);
  for (const [k, list] of Object.entries(CHOICES)) assert.equal(new Set(list.map(String)).size, list.length, k + " has a value twice");
});
