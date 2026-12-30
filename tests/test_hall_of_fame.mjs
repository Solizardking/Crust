// Crustacean Hall of Fame state & safety tests. Run: node --test tests/test_hall_of_fame.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
require("../site/hall-of-fame.js");
const { normalizeHallOfFame, avatarUrl } = globalThis.CrustHallOfFame;
const NOW = Date.parse("2026-12-30T19:00:00Z");

test("live fresh payload ranks by paid+accepted, then active, then handle", () => {
  const m = normalizeHallOfFame({
    last_sync: "2026-12-30T18:55:00Z",
    source: "github:Solizardking/Crust@main",
    contributors: [
      { github: "zoe", github_id: 10, slots: 3, paid: 0, accepted: 2, active: 1, conditional: 0 },
      { github: "amy", github_id: 11, slots: 2, paid: 0, accepted: 2, active: 0, conditional: 0 },
      { github: "bob", github_id: 12, slots: 5, paid: 1, accepted: 3, active: 1, conditional: 0 },
      { github: "<script>bad", slots: 99, paid: 99, accepted: 0, active: 0, conditional: 0 },
    ],
  }, null, NOW);
  assert.equal(m.state, "live");
  assert.deepEqual(m.contributors.map((c) => c.github), ["bob", "zoe", "amy"]);
  assert.equal(m.contributors[0].avatar, "https://avatars.githubusercontent.com/u/12?s=96");
  assert.equal(m.totals.contributors, 3);
  assert.equal(m.totals.accepted, 7);
});

test("stale live payload (>24h or missing timestamp) is never labelled live", () => {
  const old = normalizeHallOfFame({
    last_sync: "2026-12-28T10:00:00Z",
    source: "github:Solizardking/Crust@main",
    contributors: [{ github: "alice", slots: 1, paid: 0, accepted: 1, active: 0, conditional: 0 }],
  }, null, NOW);
  assert.equal(old.state, "stale");
  const missing = normalizeHallOfFame({ last_sync: "", source: "github:Solizardking/Crust@main", contributors: [] }, null, NOW);
  assert.equal(missing.state, "stale");
});

test("offline fallback uses /contributors.json and labels state as snapshot", () => {
  const snap = JSON.parse(readFileSync(new URL("../site/contributors.json", import.meta.url), "utf8"));
  const m = normalizeHallOfFame(null, snap, NOW);
  assert.equal(m.state, "snapshot");
  assert.ok(m.contributors.length >= 100, "handles 100+ real contributors");
  assert.equal(m.contributors[0].rank, 1);
});

test("unavailable when both live and fallback fail", () => {
  const m = normalizeHallOfFame(null, null, NOW);
  assert.equal(m.state, "unavailable");
  assert.equal(m.contributors.length, 0);
});

test("avatarUrl only returns GitHub avatar CDN URLs and rejects invalid handles", () => {
  assert.equal(avatarUrl({ github: "alice", github_id: 42 }), "https://avatars.githubusercontent.com/u/42?s=96");
  assert.equal(avatarUrl({ github: "alice" }), "https://avatars.githubusercontent.com/alice?s=96");
  assert.equal(avatarUrl({ github: "https://evil.example/x.png" }), "");
});

test("hall-of-fame.css respects prefers-reduced-motion", () => {
  const css = readFileSync(new URL("../site/hall-of-fame.css", import.meta.url), "utf8");
  assert.match(css, /prefers-reduced-motion:s*reduce/);
});
