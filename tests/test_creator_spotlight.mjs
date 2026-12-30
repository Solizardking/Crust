// Creator Spotlight data-contract tests. Run: node --test tests/test_creator_spotlight.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
require("../site/hall-of-fame.js");
const H = globalThis.CrustHallOfFame;
const NOW = Date.parse("2026-12-30T23:30:00Z");
const LEDGER_VERSION = "a".repeat(64);
const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf8"));
const live = (contributors, extra = {}) => ({ ledger_updated_at: "2026-12-30T21:33:56Z", ledger_version: LEDGER_VERSION, last_sync: "2026-12-30T23:20:00Z", source: "github:Solizardking/Crust@main", contributors, ...extra });
const row = (github, accepted, extra = {}) => ({ github, slots: accepted, paid: 0, accepted, active: 0, conditional: 0, ...extra });

test("ledger, directory snapshot and spotlight evidence agree on distinct slot counts", () => {
  const ledger = read("../bounties/ledger.json");
  const dir = read("../site/contributors.json");
  const spot = read("../site/spotlight.json");
  const ledgerSlots = new Map();
  for (const s of ledger.slots) {
    if (!s.contributor || !["accepted", "paid", "active"].includes(s.status)) continue;
    const st = s.status === "active" && s.stage === "activation_requested" ? "conditional" : s.status;
    ledgerSlots.set(s.slot_id, { who: s.contributor.toLowerCase(), st });
  }
  const dirSlots = new Map();
  for (const c of dir.contributors) for (const b of c.bounties) {
    assert.ok(!dirSlots.has(b.slot_id), "duplicate slot in directory: " + b.slot_id);
    dirSlots.set(b.slot_id, { who: c.github.toLowerCase(), st: b.status });
  }
  const spotSlots = new Map();
  for (const c of spot.contributors) for (const s of c.slots) {
    assert.ok(!spotSlots.has(s.slot_id), "duplicate slot in spotlight: " + s.slot_id);
    spotSlots.set(s.slot_id, { who: c.github.toLowerCase(), st: s.status });
  }
  assert.equal(dirSlots.size, ledgerSlots.size);
  for (const [id, v] of ledgerSlots) {
    assert.deepEqual(dirSlots.get(id), v, "directory mismatch " + id);
    assert.deepEqual(spotSlots.get(id), v, "spotlight mismatch " + id);
  }
  assert.equal(spot.ledger_updated_at, ledger.updated_at);
  assert.equal(spot.directory_snapshot, dir.snapshot);
  assert.equal(spot.ledger_version, dir.ledger_version);
  assert.match(spot.ledger_version, /^[a-f0-9]{64}$/);
});

test("no hardcoded counts: the client scripts contain no contributor totals", () => {
  const js = readFileSync(new URL("../site/hall-of-fame.js", import.meta.url), "utf8");
  const ledger = read("../bounties/ledger.json");
  const counts = {};
  ledger.slots.forEach((s) => { counts[s.status] = (counts[s.status] || 0) + 1; });
  for (const n of [ledger.slots.length, counts.accepted, counts.active]) {
    assert.ok(!new RegExp("(^|[^\\w.])" + n + "([^\\w.]|$)").test(js.replace(/\/\*[\s\S]*?\*\//g, "")), "hardcoded " + n);
  }
  const html = readFileSync(new URL("../site/index.html", import.meta.url), "utf8");
  const sec = html.slice(html.indexOf('id="hall-of-fame"'), html.indexOf("</section>", html.indexOf('id="hall-of-fame"')));
  assert.ok(!/\b\d{2,}\s+(accepted|contributors|paid)/i.test(sec));
});

test("spotlight evidence carries no wallets, X handles, notes or claim fields", () => {
  const spot = read("../site/spotlight.json");
  const ledger = read("../bounties/ledger.json");
  const allowedTop = new Set(["github", "github_id", "slots", "community_entries"]);
  const allowedSlot = new Set(["slot_id", "title", "status", "track", "issue", "accepted_at", "evidence", "references", "pr"]);
  for (const c of spot.contributors) for (const k of Object.keys(c)) assert.ok(allowedTop.has(k), k);
  for (const c of spot.contributors) for (const s of c.slots) for (const k of Object.keys(s)) assert.ok(allowedSlot.has(k), k);
  const text = JSON.stringify(spot);
  for (const k of ["contributor_x", "tx_signature", "paid_at", "paid_asset", "wallet", "stage", "claim_"]) assert.ok(!text.includes('"' + k), k);
  const xs = new Set(ledger.slots.map((s) => s.contributor_x).filter((x) => typeof x === "string" && x.length > 2));
  for (const x of xs) assert.ok(!text.includes('"' + x + '"'), "x handle leaked");
});

test("duplicate handles (case) and duplicate slots are normalized", () => {
  const m = H.buildModel({ live: live([row("Alice", 2), row("alice", 5), row("bob", 1)]), nowMs: NOW });
  assert.equal(m.contributors.length, 2);
  assert.equal(m.stats.duplicates, 1);
  const snap = { snapshot: "2026-12-30T21:00:00Z", contributors: [
    { github: "Carol", bounties: [{ slot_id: "A", status: "accepted" }, { slot_id: "A", status: "accepted" }] },
    { github: "carol", bounties: [{ slot_id: "B", status: "active" }] },
  ] };
  const s = H.buildModel({ snapshot: snap, nowMs: NOW });
  assert.equal(s.contributors.length, 1);
  assert.equal(s.contributors[0].accepted, 1);
  assert.equal(s.contributors[0].active, 1);
  assert.equal(s.stats.duplicateSlots, 1);
});

test("accepted and paid stay separate; paid awards still count as accepted awards for rank", () => {
  const m = H.buildModel({ live: live([row("payer", 1, { paid: 2, slots: 3 }), row("acc", 2)]), nowMs: NOW });
  assert.equal(m.totals.accepted, 3);
  assert.equal(m.totals.paid, 2);
  const r = H.rankView(m, {}).rows;
  assert.equal(r[0].github, "payer");
  assert.equal(r[0].accepted, 1);
  assert.equal(r[0].paid, 2);
});

test("ties share a competition rank (1, 2, 2, 4); order within ties is active then handle", () => {
  const m = H.buildModel({ live: live([
    row("top", 5), row("zed", 3), row("amy", 3, { active: 1, slots: 4 }), row("bob", 3), row("low", 1),
  ]), nowMs: NOW });
  const r = H.rankView(m, {}).rows;
  assert.deepEqual(r.map((c) => [c.github, c.rank]), [["top", 1], ["amy", 2], ["bob", 2], ["zed", 2], ["low", 5]]);
  assert.deepEqual(r.map((c) => c.tied), [false, true, true, true, false]);
});

test("stale live payload is labelled stale, never live", () => {
  const m = H.buildModel({ live: live([row("a", 1)], { last_sync: "2026-12-27T00:00:00Z" }), nowMs: NOW });
  assert.equal(m.state, "stale");
  const cached = H.buildModel({ live: live([row("a", 1)], { source: "cache" }), nowMs: NOW });
  assert.equal(cached.state, "stale");
});

test("fallback snapshot is labelled snapshot with its own date", () => {
  const snap = read("../site/contributors.json");
  const m = H.buildModel({ live: null, snapshot: snap, nowMs: NOW });
  assert.equal(m.state, "snapshot");
  assert.equal(m.timestamp, snap.snapshot);
  assert.equal(m.source, "/contributors.json");
});

test("malformed rows are skipped and counted", () => {
  const m = H.buildModel({ live: live([
    row("ok", 1), null, { github: "<img src=x onerror=alert(1)>", accepted: 9 }, { github: "neg", accepted: -1, paid: 0, active: 0, conditional: 0 },
    { github: "str", accepted: "3", paid: 0, active: 0, conditional: 0 }, "junk",
  ]), nowMs: NOW });
  assert.deepEqual(m.contributors.map((c) => c.github).sort(), ["ok", "str"]);
  assert.equal(m.stats.malformed, 4);
  const none = H.buildModel({ live: { contributors: "nope" }, snapshot: { contributors: 5 }, nowMs: NOW });
  assert.equal(none.state, "unavailable");
});

test("evidence URL allowlist refuses unsafe or foreign links", () => {
  const ok = "https://github.com/Solizardking/Crust/pull/849";
  assert.equal(H.safeEvidenceUrl(ok), ok);
  assert.equal(H.safeEvidenceUrl(ok + "#issuecomment-123"), ok + "#issuecomment-123");
  for (const bad of [
    "javascript:alert(1)", "http://github.com/Solizardking/Crust/pull/1", "https://github.com/evil/Crust/pull/1",
    "https://github.com/Solizardking/private-repo/pull/1", "https://github.com.evil.io/Solizardking/Crust/pull/1",
    "https://github.com/Solizardking/Crust/pull/1?x=1", "https://github.com/Solizardking/Crust/pull/1#javascript:alert(1)",
    "https://user@github.com/Solizardking/Crust/pull/1", "//github.com/Solizardking/Crust/pull/1", 42, null,
  ]) assert.equal(H.safeEvidenceUrl(bad), null, String(bad));
});

test("bad evidence links are dropped from receipts", () => {
  const ev = { schema: "crust/creator-spotlight/v1", ledger_updated_at: "2026-12-30T21:33:56Z", ledger_version: LEDGER_VERSION, contributors: [{ github: "a", slots: [
    { slot_id: "S1", title: "<b>x</b>", status: "accepted", track: "Validator", issue: "javascript:alert(1)",
      references: ["https://evil.example/x", "https://github.com/Solizardking/Crust/issues/1"],
      pr: { url: "javascript:alert(1)", github: "merged" } },
  ] }] };
  const m = H.buildModel({ live: live([row("a", 1)]), evidence: ev, nowMs: NOW });
  const s = m.contributors[0].evidence[0];
  assert.equal(s.issue, null);
  assert.deepEqual(s.references, ["https://github.com/Solizardking/Crust/issues/1"]);
  assert.equal(s.pr, null);
  assert.equal(m.stats.badUrls, 3);
});

test("week and track views use dated slot evidence; merged PR ranking counts distinct merged PRs", () => {
  const spot = read("../site/spotlight.json");
  const snap = read("../site/contributors.json");
  const m = H.buildModel({ snapshot: snap, evidence: spot, nowMs: NOW });
  assert.ok(m.evidenceAvailable);
  const all = H.rankView(m, {}).rows;
  const week = H.rankView(m, { timeframe: "week" });
  assert.ok(week.evidenceUsed);
  assert.ok(week.rows.length <= all.length);
  const anchor = m.anchor;
  let expected = 0;
  for (const c of spot.contributors) for (const s of c.slots) {
    if (!["accepted", "paid"].includes(s.status) || !s.accepted_at) continue;
    const t = Date.parse(s.accepted_at.length === 10 ? s.accepted_at + "T00:00:00Z" : s.accepted_at);
    if (t >= anchor - 7 * 864e5 && t <= anchor) expected++;
  }
  assert.equal(week.rows.reduce((n, c) => n + c.done, 0), expected);
  const track = m.tracks[0];
  const tv = H.rankView(m, { track }).rows;
  for (const c of tv) assert.ok(c.evidence.some((s) => s.track === track));
  const merged = H.rankView(m, { sort: "merged" });
  assert.equal(merged.mode, "merged");
  for (let i = 1; i < merged.rows.length; i++) assert.ok(merged.rows[i - 1].merged_prs >= merged.rows[i].merged_prs);
  const noEv = H.buildModel({ snapshot: snap, evidence: null, nowMs: NOW });
  assert.equal(H.rankView(noEv, { timeframe: "week" }).rows.length, 0);
});

test("real repository data: canonical totals match the ledger and nothing is paid unless the ledger says so", () => {
  const ledger = read("../bounties/ledger.json");
  const snap = read("../site/contributors.json");
  const m = H.buildModel({ snapshot: snap, nowMs: NOW });
  const paid = ledger.slots.filter((s) => s.status === "paid").length;
  assert.equal(m.totals.paid, paid);
});

test("scripts build DOM with textContent only and ship a reduced-motion fallback", () => {
  const js = readFileSync(new URL("../site/hall-of-fame.js", import.meta.url), "utf8");
  assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(/.test(js));
  const css = readFileSync(new URL("../site/hall-of-fame.css", import.meta.url), "utf8");
  assert.match(css, /prefers-reduced-motion:\s*reduce/);
});

function evidenceFor(status, extra = {}) {
  return {
    schema: "crust/creator-spotlight/v1",
    ledger_updated_at: "2026-12-30T21:33:56Z",
    ledger_version: LEDGER_VERSION,
    sources: { github: { status: "ok", fetched_at: "2026-12-30T23:16:45Z" } },
    contributors: [{ github: "Alice", slots: [{
      slot_id: "S1", status, accepted_at: "2026-12-29", track: "Oracle",
      pr: { url: "https://github.com/Solizardking/Crust/pull/1", github: "merged" }
    }] }],
    ...extra,
  };
}

test("canonical live status split must agree, not just accepted plus paid", () => {
  const m = H.buildModel({ live: live([row("Alice", 1)]), evidence: evidenceFor("paid"), nowMs: NOW });
  assert.equal(m.evidenceAvailable, false);
  assert.match(m.evidenceReason, /status counts differ/);
  assert.equal(m.contributors[0].evidence, null);
  assert.equal(H.rankView(m, {}).rows[0].paid, 0);
  assert.equal(H.rankView(m, { timeframe: "week" }).rows.length, 0);
  assert.equal(H.rankView(m, { track: "Oracle" }).rows.length, 0);
});
test("unknown or changed ledger revision never enables stale details or filters", () => {
  for (const rev of [undefined, "2026-12-30T23:00:00Z"]) {
    const m = H.buildModel({ live: live([row("Alice", 1)], { ledger_updated_at: rev }), evidence: evidenceFor("accepted"), nowMs: NOW });
    assert.equal(m.evidenceAvailable, false);
    assert.match(m.evidenceReason, /ledger versions/);
    assert.equal(H.rankView(m, { sort: "merged" }).mode, "accepted");
  }
});
test("status counts and timestamp agree, but stale or partial GitHub merge cache cannot rank", () => {
  for (const github of [{status: "partial", fetched_at: "2026-12-30T23:16:45Z"}, {status: "ok", fetched_at: "2026-12-25T00:00:00Z"}]) {
    const m = H.buildModel({ live: live([row("Alice", 1)]), evidence: evidenceFor("accepted", { sources: { github } }), nowMs: NOW });
    assert.equal(m.evidenceAvailable, true);
    assert.equal(m.mergeEvidenceAvailable, false);
    assert.equal(m.contributors[0].evidence[0].pr.github, "unknown");
    assert.equal(H.rankView(m, { sort: "merged" }).mode, "accepted");
    assert.equal(H.rankView(m, { timeframe: "week" }).rows[0].done, 1);
  }
});
test("requested slots remain separate from active slots and are filtered correctly", () => {
  const m = H.buildModel({ live: live([row("Alice", 0, {conditional: 1})]), evidence: evidenceFor("conditional"), nowMs: NOW });
  assert.equal(m.evidenceAvailable, true);
  const r = H.rankView(m, { track: "Oracle" }).rows[0];
  assert.equal(r.active, 0);
  assert.equal(r.conditional, 1);
  assert.equal(r.slots, 1);
});
test("out-of-window future acceptance cannot inflate a weekly ranking", () => {
  const ev = evidenceFor("accepted");
  ev.contributors[0].slots[0].accepted_at = "2027-01-01";
  const m = H.buildModel({ live: live([row("Alice", 1)]), evidence: ev, nowMs: NOW });
  assert.equal(m.evidenceAvailable, true);
  assert.equal(m.contributors[0].week_accepted, 0);
  assert.equal(H.rankView(m, { timeframe: "week" }).rows.length, 0);
  assert.deepEqual(H.recentShips(m), []);
});
test("extra dated evidence for an account not in the live ledger is withheld", () => {
  const ev = evidenceFor("accepted");
  ev.contributors.push({ github: "Former", slots: [{slot_id:"S2",status:"paid"}] });
  const m = H.buildModel({ live: live([row("Alice", 1)]), evidence: ev, nowMs: NOW });
  assert.equal(m.evidenceAvailable, false);
});

test("same date and counts but different slot projection is not treated as matching evidence", () => {
  const m = H.buildModel({ live: live([row("Alice", 1)], {ledger_version: "b".repeat(64)}), evidence: evidenceFor("accepted"), nowMs: NOW });
  assert.equal(m.evidenceAvailable, false);
  assert.match(m.evidenceReason, /ledger versions/);
  assert.equal(m.contributors[0].evidence, null);
});
