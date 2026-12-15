import test from "node:test";
import assert from "node:assert/strict";
import { cleanItems, ignoreKey } from "../lib/ignores.js";

test("an issue is keyed by watch and check, brand-level issues by brand", () => {
  assert.equal(ignoreKey({ id: "abc123def456", check: "size" }), "abc123def456|size");
  assert.equal(ignoreKey({ id: null, brand: "Squale", check: "coverage" }), "brand:Squale|coverage");
});

test("cleanItems accepts good items and trims long text", () => {
  const [i] = cleanItems([{ id: "abc123def456", check: "size", brand: "Xeric", name: "Vendetta", detail: "x".repeat(900) }]);
  assert.equal(i.key, "abc123def456|size");
  assert.equal(i.detail.length, 500);
});

test("cleanItems rejects bad input", () => {
  assert.throws(() => cleanItems([]), /Nothing/);
  assert.throws(() => cleanItems([{ id: "abc123def456", check: "nope" }]), /Unknown check/);
  assert.throws(() => cleanItems([{ id: "../etc", check: "size" }]), /Bad watch id/);
  assert.throws(() => cleanItems([{ id: null, check: "coverage" }]), /needs a brand/);
});
