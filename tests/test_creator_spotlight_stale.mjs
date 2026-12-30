// Stale snapshot / mismatch tests for the Creator Spotlight. Run: node --test tests/test_creator_spotlight_stale.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
require("../site/hall-of-fame.js");
const H = globalThis.CrustHallOfFame;
const NOW = Date.parse("2026-12-30T23:40:00Z");
const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf8"));
const clone = (x) => JSON.parse(JSON.stringify(x));

const live = (contributors) => ({ last_sync: "2026-12-30T23:39:00Z", source: "github:Solizardking/Crust@main", count: contributors.length, contributors });
const acct = (github, c) => ({ github, slots: (c.paid || 0) + (c.accepted || 0) + (c.active || 0) + (c.conditional || 0), paid: 0, accepted: 0, active: 0, conditional: 0, ...c });
const ledger = (slots, updated = "2026-12-30T23:00:00Z") => ({ ledger_updated_at: updated, slots: slots.map(([slot_id, contributor, status, stage]) => ({ slot_id, contributor, status, stage: stage || null, contributor_x: "@secret", note: "private" })) });

function evidence(people, updated = "2026-12-29T00:00:00Z") {
  return {
    schema: "crust/creator-spotlight/v1",
    ledger_updated_at: updated,
    ledger_commit: "a".repeat(40),
    sources: { github: { status: "ok", fetched_at: updated } },
    contributors: Object.entries(people).map(([github, slots]) => ({
      github,
      slots: slots.map(([slot_id, status]) => ({ slot_id, title: slot_id, status, track: "Validator", accepted_at: status === "accepted" || status === "paid" ? "2026-12-29T00:00:00Z" : null, references: [] })),
      community_entries: [],
    })),
  };
}
const slotOf = (m, who, id) => m.contributors.find((c) => c.github === who).evidence.find((s) => s.slot_id === id);

test("stale paid flag: snapshot says paid, live ledger says accepted -> live wins", () => {
  const m = H.buildModel({
    live: live([acct("alice", { accepted: 1 })]),
    evidence: evidence({ alice: [["S1", "paid"]] }),
    liveSlots: ledger([["S1", "alice", "accepted"]]),
    nowMs: NOW,
  });
  const s = slotOf(m, "alice", "S1");
  assert.equal(s.status, "accepted");
  assert.equal(s.snapshot_status, "paid");
  assert.equal(s.status_state, "corrected");
  assert.equal(m.contributors[0].paid, 0);
  assert.equal(m.recon.corrected, 1);
});

test("stale accepted flag: snapshot says accepted, live ledger says active -> live wins", () => {
  const m = H.buildModel({
    live: live([acct("bob", { active: 1 })]),
    evidence: evidence({ bob: [["S2", "accepted"]] }),
    liveSlots: ledger([["S2", "bob", "active", "activated_pr_pending"]]),
    nowMs: NOW,
  });
  const s = slotOf(m, "bob", "S2");
  assert.equal(s.status, "active");
  assert.equal(s.status_state, "corrected");
  assert.equal(m.contributors[0].week_accepted, 0, "corrected slot is not counted as accepted this week");
  const week = H.rankView(m, { timeframe: "week" }).rows.find((r) => r.github === "bob");
  assert.ok(!week || week.done === 0);
});

test("stale accepted flag: slot no longer held in the live ledger is never shown accepted", () => {
  const m = H.buildModel({
    live: live([acct("carol", { active: 1 })]),
    evidence: evidence({ carol: [["S3", "accepted"], ["S4", "active"]] }),
    liveSlots: ledger([["S3", "carol", "open"], ["S4", "carol", "active"]]),
    nowMs: NOW,
  });
  assert.equal(slotOf(m, "carol", "S3").status, "unverified");
  assert.equal(slotOf(m, "carol", "S3").status_state, "stale");
});

test("slot reassigned to another account in the live ledger is not credited from the snapshot", () => {
  const m = H.buildModel({
    live: live([acct("dave", { accepted: 1 }), acct("erin", { accepted: 1 })]),
    evidence: evidence({ dave: [["S5", "accepted"]] }),
    liveSlots: ledger([["S5", "erin", "accepted"]]),
    nowMs: NOW,
  });
  assert.equal(slotOf(m, "dave", "S5").status, "unverified");
});

test("agreeing live ledger keeps statuses and marks them live", () => {
  const m = H.buildModel({
    live: live([acct("alice", { accepted: 1, paid: 1 })]),
    evidence: evidence({ alice: [["S1", "paid"], ["S6", "accepted"]] }, "2026-12-30T23:00:00Z"),
    liveSlots: ledger([["S1", "alice", "paid"], ["S6", "alice", "accepted"]]),
    nowMs: NOW,
  });
  assert.equal(slotOf(m, "alice", "S1").status, "paid");
  assert.equal(slotOf(m, "alice", "S1").status_state, "live");
  assert.equal(m.recon.mode, "live-slots");
  assert.equal(m.recon.ledger_match, "match");
});

test("ledger updated_at mismatch between spotlight.json and the live ledger is detected", () => {
  const m = H.buildModel({
    live: live([acct("alice", { accepted: 1 })]),
    evidence: evidence({ alice: [["S1", "accepted"]] }, "2026-12-28T00:00:00Z"),
    liveSlots: ledger([["S1", "alice", "accepted"]], "2026-12-30T21:33:56Z"),
    nowMs: NOW,
  });
  assert.equal(m.recon.ledger_match, "mismatch");
  assert.equal(m.evidence.ledger_commit, "a".repeat(40));
});

test("no live per-slot ledger: stale paid flag is demoted when live counts say 0 paid", () => {
  const m = H.buildModel({
    live: live([acct("alice", { accepted: 2 })]),
    evidence: evidence({ alice: [["S1", "paid"], ["S6", "accepted"]] }),
    liveSlots: null,
    nowMs: NOW,
  });
  assert.equal(m.recon.mode, "live-counts");
  const s1 = slotOf(m, "alice", "S1");
  assert.notEqual(s1.status, "paid");
  assert.equal(s1.status_state, "stale");
});

test("no live per-slot ledger: stale accepted flags are marked stale when live accepted count is lower", () => {
  const m = H.buildModel({
    live: live([acct("bob", { accepted: 1, active: 1 })]),
    evidence: evidence({ bob: [["S2", "accepted"], ["S7", "accepted"]] }),
    liveSlots: null,
    nowMs: NOW,
  });
  for (const id of ["S2", "S7"]) assert.equal(slotOf(m, "bob", id).status_state, "stale");
  const week = H.rankView(m, { timeframe: "week" }).rows.find((r) => r.github === "bob");
  assert.ok(!week || week.done === 0, "stale accepted statuses are not counted");
});

test("offline: fallback snapshot wins over a disagreeing spotlight.json", () => {
  const snap = { snapshot: "2026-12-30T21:33:56Z", contributors: [{ github: "alice", bounties: [{ slot_id: "S1", status: "accepted" }] }] };
  const m = H.buildModel({ live: null, snapshot: snap, evidence: evidence({ alice: [["S1", "paid"]] }), nowMs: NOW });
  assert.equal(m.state, "snapshot");
  const s = slotOf(m, "alice", "S1");
  assert.equal(s.status, "accepted");
  assert.equal(s.status_state, "corrected");
});

test("live slot payload fields beyond slot id, contributor and status are not retained", () => {
  const m = H.buildModel({
    live: live([acct("alice", { accepted: 1 })]),
    evidence: evidence({ alice: [["S1", "accepted"]] }),
    liveSlots: ledger([["S1", "alice", "accepted"]]),
    nowMs: NOW,
  });
  const text = JSON.stringify(m);
  assert.ok(!text.includes("@secret"));
  assert.ok(!text.includes("private"));
});

test("committed spotlight.json records the source ledger commit and updated_at", () => {
  const spot = read("../site/spotlight.json");
  const ledgerJson = read("../bounties/ledger.json");
  assert.match(spot.ledger_commit, /^[0-9a-f]{40}$/);
  assert.equal(spot.ledger_updated_at, ledgerJson.updated_at);
});

test("age text is human readable", () => {
  assert.equal(H.ageText("2026-12-30T21:40:00Z", NOW), "2 h old");
  assert.equal(H.ageText("2026-12-30T23:10:00Z", NOW), "30 min old");
  assert.equal(H.ageText(null, NOW), "age unknown");
});

test("repository data today: live-shaped counts agree with spotlight evidence", () => {
  const snap = read("../site/contributors.json");
  const spot = read("../site/spotlight.json");
  const m = H.buildModel({ snapshot: snap, evidence: spot, nowMs: NOW });
  assert.equal(m.recon.snapshot_vs_evidence, 0);
  assert.equal(m.recon.ledger_match, "match");
  void clone;
});
