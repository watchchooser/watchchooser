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

// Corrections we made ourselves carry no "community" mark. They must still show on the watch's own page (they did not until 30 Dec 2026).
async function runWatchPage(fields) {
  const w = { id: "abc123", brand: "Vortic", name: "Chicago", url: "https://x.test/", variants: [], na: [] };
  const td = { dataset: { k: "crystal" }, innerHTML: "Unknown" }, badges = [];
  const h1 = { insertAdjacentHTML: (_, html) => badges.push(html) };
  const document = { getElementById: id => (id === "wdata" ? { textContent: JSON.stringify(w) } : null), addEventListener() {}, dispatchEvent() {}, createElement: () => ({ style: {}, setAttribute() {}, append() {}, appendChild() {} }), head: { appendChild() {}, append() {} }, body: { appendChild() {}, classList: { toggle() {} } },
    querySelector: s => (/h1/.test(s) ? h1 : null), querySelectorAll: s => (s.startsWith("td[data-k]") ? [td] : []) };
  const window = {}, location = { search: "", href: "https://watchchooser.com/" };
  const fetch = async u => ({ ok: true, json: async () => (String(u).startsWith("/overrides-base") ? { at: "2026-12-30 00:00:00", overrides: { abc123: fields }, listings: {} } : { overrides: {}, listings: {} }) });
  const run = f => new Function("window", "document", "location", "fetch", "localStorage", "WC", fs.readFileSync(new URL("../" + f, import.meta.url), "utf8"));
  const store = { getItem: () => null, setItem() {} };
  run("fields.js")(window, document, location, fetch, store);
  const WC = { ...window.WC, mountTray() {}, carousel: () => ({ sync() {} }) }; window.WC = WC;
  run("watch-page.js")(window, document, location, fetch, store, WC);
  await new Promise(r => setTimeout(r, 20));
  return { cell: td.innerHTML, badges };
}
test("a watch's own page shows our corrections, with the badge only for visitors' ones", async () => {
  const ours = await runWatchPage({ crystal: { state: "value", value: "Sapphire" } });
  assert.match(ours.cell, /Sapphire/); assert.equal(ours.badges.length, 0);
  const theirs = await runWatchPage({ crystal: { state: "value", value: "Mineral", c: 1 } });
  assert.match(theirs.cell, /Mineral/); assert.equal(theirs.badges.length, 1);
  assert.equal((await runWatchPage({})).cell, "Unknown");
});

test("a wrong picture is replaced, or taken off, with the colourways that share it", async () => {
  const window = {}, document = { addEventListener() {}, dispatchEvent() {}, createElement: () => ({ style: {} }), head: { appendChild() {} }, body: { classList: { toggle() {} } } };
  const images = [{ id: "aaaaaa", v: "", url: "https://x.test/good.jpg" }, { id: "bbbbbb", v: "", url: "none" }, { id: "cccccc", v: "", url: "javascript:alert(1)" }];
  const fetch = async u => ({ ok: true, json: async () => (String(u).startsWith("/overrides-base") ? { at: "2026-12-30 00:00:00", overrides: {}, listings: {}, images } : { overrides: {}, listings: {} }) });
  new Function("window", "document", "location", "fetch", "localStorage", fs.readFileSync(new URL("../fields.js", import.meta.url), "utf8"))(window, document, { search: "" }, fetch, { getItem: () => null, setItem() {} });
  const w = id => ({ id, image_url: "logo.png", variants: [{ s: "a", image_url: "logo.png" }, { s: "b", image_url: "b.jpg" }] });
  const ws = [w("aaaaaa"), w("bbbbbb"), w("cccccc")];
  await window.WC.applyOverrides(ws);
  assert.deepEqual(ws.map(x => [x.image_url, x.variants[0].image_url, x.variants[1].image_url]),
    [["https://x.test/good.jpg", "https://x.test/good.jpg", "b.jpg"], [null, null, "b.jpg"], ["logo.png", "logo.png", "b.jpg"]]);
});
