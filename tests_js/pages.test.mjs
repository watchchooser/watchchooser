import test from "node:test"; import assert from "node:assert";
import { applyEdit, EDITABLE } from "../lib/pages.js"; import { renderMarkdown } from "../lib/news.js";
test("feedback keeps its form, guides are editable", () => {
  const html = '<body><main class="list-page feedback"><h1>Feedback</h1><p>old</p><form id="fb">F</form><p><a id="fb-addr"></a></p></main></body>';
  const out = applyEdit(html, { title: "Feedback", body: "new text" });
  assert.match(out, /new text<\/p><form id="fb">F<\/form><p><a id="fb-addr">/); assert.ok(!out.includes("old"));
  assert.ok(EDITABLE.some(([p]) => p === "/guides/watch-size/") && EDITABLE.some(([p]) => p === "/feedback/"));
});
test("tables render", () => {
  const h = renderMarkdown("| Range | Watches |\n|---|---|\n| Under 36 mm | 12 |\n\nafter");
  assert.match(h, /<thead><tr><th>Range<\/th><th>Watches<\/th><\/tr><\/thead><tbody><tr><th scope="row">Under 36 mm<\/th><td>12<\/td>/); assert.match(h, /<p>after<\/p>/);
});
