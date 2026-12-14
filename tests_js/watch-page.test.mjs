// The stand-alone watch page (watch.html?id=…) must draw: it once crashed on every listing ("w is not defined").
import test from "node:test";
import assert from "node:assert";
import fs from "node:fs";

test("watch.html variant labels work outside renderWatch", () => {
  const src = fs.readFileSync(new URL("../watch.html", import.meta.url), "utf8");
  const lines = src.split("\n").filter(l => /^(let CUR|const vLabel|const vHTML)/.test(l)).join("\n");
  const esc = s => String(s), WC = { money: (w, p) => "$" + p };
  const { vHTML, set } = new Function("esc", "WC", lines + "\nreturn {vHTML, set: w => { CUR = w; }};")(esc, WC);
  assert.equal(vHTML({ name: "Blue", price: 5 }), "Blue");
  set({ variants: [{ price: 5 }, { price: 9 }] });
  assert.match(vHTML({ name: "Red", price: 9, available: false }), /^Red · \$9 · <span class="so">Sold out<\/span>$/);
});
