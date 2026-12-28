const test = require("node:test");
const assert = require("node:assert/strict");
const {classify, github, dashboard, features} = require("../site/verification.js");
const data = require("../site/evidence-catalog.json");

test("catalog links, scopes and named replays", () => {
  const ids = new Set(data.records.map(r => r.id));
  for (const id of Object.values(features).flat()) assert.ok(ids.has(id));
  for (const r of data.records) {
    assert.ok(r.limit && r.result);
    github(r.source);
    r.checks.forEach(c => github(c.url));
    assert.equal(classify(r).replay, r.level === "reproduced");
  }
  assert.equal(data.records.filter(r => classify(r).replay).length,
    data.levels.reproduced.count);
});

test("reject self-replay and unsafe links, exclude pending proofs", () => {
  const r = {author: "A", level: "reproduced", kind: "proof",
    checks: [{by: "a", outcome: "same_result"}]};
  assert.throws(() => classify(r));
  assert.equal(classify({...r, level: "prototype"}).proof, false);
  assert.throws(() => github("javascript:alert(1)"));
  assert.throws(() => github("https://github.com.example.org/"));
});

test("render, combine filters, reset and open a feature", async () => {
  class Element {
    value = "";
    children = [];
    add(item) { this.children.push(item); }
    append(item) { this.add(item); }
    set textContent(value) { this.text = String(value); }
    get textContent() {
      return (this.text || "") + this.children.map(c => c.textContent).join("");
    }
  }
  const nodes = {};
  const get = id => nodes[id] ??= new Element();
  global.document = {getElementById: get, querySelector: get,
    createElement: () => new Element(), createDocumentFragment: () => new Element()};
  global.Option = class {};
  try {
    assert.throws(() => dashboard({...data, records: [data.records[0], data.records[0]]}));
    dashboard(data);
    const form = get("form");
    const rows = get("rows").children[0].children;
    assert.equal(rows.length, data.records.length);
    form.reset = () => {
      form.onreset();
      for (const key of ["query", "level", "kind", "track"]) get(key).value = "";
    };
    get("kind").value = "proof";
    get("level").value = "prototype";
    form.oninput();
    assert.equal(rows.filter(r => !r.hidden).length,
      data.records.filter(r => r.kind === "proof" && r.level === "prototype").length);
    get("query").value = "absent-query-xyz";
    form.oninput();
    assert.ok(rows.every(r => r.hidden));
    get("features").children[0].children[0].onclick();
    await Promise.resolve();
    assert.ok(rows.every(r => !r.hidden));
    assert.ok(rows.find(r => r.id === "EV-0003").open);
  } finally {
    delete global.document;
    delete global.Option;
  }
});

test("ownership receipt remains outside catalog counts", () => {
  const html = require("node:fs").readFileSync(require.resolve("../site/verification.html"), "utf8");
  assert.match(html, /3,906 traces matched/);
  assert.match(html, /third-party review pending/);
  assert.match(html, /blob\/[a-f0-9]{40}\/site\/ownership-replay.json/);
  assert.ok(!Object.hasOwn(features, "Native ownership preview"));
});
