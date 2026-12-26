import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");

test("board and claim pages state the preserved Dec 30 / Dec 31 commitments and the 100-accepted universal gate", () => {
  const app = read("../public/app.js");
  assert.doesNotMatch(app, /"Payout deadline " \+ d\.payout_deadline/);
  assert.match(app, /original 2026-12-30/);
  assert.match(app, /commitments preserved on their original schedule/);
  assert.match(app, /universal claims at crust\.trade\/claim open at/);
  for (const page of ["../public/claim.html", "../public/index.html", "../public/contribute.html"]) {
    const html = read(page);
    assert.match(html, /original 2026-12-30 or 2026-12-31 payout deadline keep/, page);
    assert.doesNotMatch(html, /nothing is paid/, page);
  }
  assert.match(read("../public/claim.html"), /100 accepted bounties/);
});

test("ledger keeps the original global payout_deadline field and per-slot deadlines", () => {
  const ledger = JSON.parse(read("../data/ledger.json"));
  assert.equal(ledger.payout_deadline, "2026-12-30");
  const accepted = ledger.slots.filter((s) => s.status === "accepted");
  assert.ok(accepted.some((s) => s.deadline === "2026-12-30"));
  assert.ok(accepted.some((s) => s.deadline === "2026-12-31"));
});
