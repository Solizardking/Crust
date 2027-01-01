import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createClaims } from "../claims.mjs";
import { listContributors, renderBoardSvg } from "../contributors.mjs";
import { computeTotals, createBoard, createServer } from "../server.mjs";

const ROOT = new URL("../../", import.meta.url);
const read = (p) => JSON.parse(fs.readFileSync(new URL(p, ROOT), "utf8"));
const card = (slots, more = {}) => renderBoardSvg({ ledger: { slots, updated_at: "2026-12-24T19:38:00Z" }, totals: computeTotals(slots), lastSync: "2026-12-24T19:40:00Z", live: true, ...more });
const slot = (i, contributor, status = "active", more = {}) => ({ slot_id: "s" + i, issue: i, title: "T", status, contributor, reward_sol: 0.25, ...more });

async function listen(t, server) {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  t.after(() => server.close());
  return "http://127.0.0.1:" + server.address().port;
}

test("the card and the public directory name the same people with the same counts", () => {
  // Built here from today's ledger, because the committed directory can be a sync behind.
  const built = JSON.parse(execFileSync("python3", ["-c", "import json, build_contributors as b; print(json.dumps(b.build()))"], { cwd: fileURLToPath(new URL("scripts/", ROOT)) }));
  const count = (c) => c.bounties.reduce((n, b) => ({ ...n, [b.status]: (n[b.status] || 0) + 1 }), {});
  const directory = Object.fromEntries(built.contributors.filter((c) => c.bounties.length).map((c) => [c.github, count(c)]));
  const mine = Object.fromEntries(listContributors(read("bounties/ledger.json")).map((p) =>
    [p.github, Object.fromEntries(["paid", "accepted", "active", "conditional"].filter((k) => p[k]).map((k) => [k, p[k]]))]));
  assert.deepEqual(mine, directory);
});

test("open slots, bad names and private repositories are never listed", () => {
  const slots = [slot(1, "Ann"), slot(2, "ann", "accepted"), slot(3, null, "open"), slot(4, "<b>x"), slot(5, "Bob", "active", { issue_repo: "Solizardking/secret" }),
    slot(6, "Cy", "active", { stage: "activation_requested" })];
  assert.deepEqual(listContributors({ slots }), [
    { github: "Ann", slots: 2, paid: 0, accepted: 1, active: 1, conditional: 0 },
    { github: "Cy", slots: 1, paid: 0, accepted: 0, active: 0, conditional: 1 }]);
});

test("the card works inside GitHub's image proxy and says when it is a cached copy", () => {
  const svg = card([slot(1, "Ann", "accepted")]);
  assert.match(svg, />@Ann</);
  assert.match(svg, />LIVE</);
  assert.doesNotMatch(svg, /<style|<script|<image|<foreignObject|href=|url\((?!#)/);
  assert.match(card([slot(1, "Ann")], { live: false }), />CACHED</);
  assert.match(card([]), /No slot has been taken yet/);
  const many = card(Array.from({ length: 40 }, (_, i) => slot(i, "user" + i)));
  assert.match(many, />\+9 more</);
  assert.equal(many.match(/>@user/g).length, 31);
});

test("the card, the JSON and the page are served, and the card is never stored", async (t) => {
  const base = await listen(t, createServer({ board: createBoard({ remote: false }), claims: createClaims({ board: null, env: {} }) }));
  const r = await fetch(base + "/api/board.svg");
  assert.equal(r.status, 200);
  assert.match(r.headers.get("content-type"), /^image\/svg\+xml/);
  assert.match(r.headers.get("cache-control"), /no-store/);
  const people = await (await fetch(base + "/api/contributors")).json();
  assert.equal(people.count, people.contributors.length);
  assert.match(await (await fetch(base + "/contribute")).text(), /Contribute to Crust/);
  for (const p of ["/contribute.css", "/contribute.js"]) assert.equal((await fetch(base + p)).status, 200, p);
});

// fetch() does not let a test set Host.
const get = (base, p, headers = {}, method = "GET") => new Promise((resolve, reject) => {
  const req = http.request(base + p, { headers, method }, (res) => {
    let body = "";
    res.on("data", (d) => (body += d)).on("end", () => resolve({ status: res.statusCode, headers: res.headers, body }));
  });
  req.on("error", reject).end();
});
const HOST = { host: "contribute.crust.trade" };

function withClaims(more) {
  const board = createBoard({ remote: false });
  const env = { CLAIMS_DIR: fs.mkdtempSync(path.join(os.tmpdir(), "contribute-")), CLAIMS_KEY: "ab".repeat(32), CLAIMS_OWNER_ID: "1",
    GITHUB_CLIENT_ID: "cid", GITHUB_CLIENT_SECRET: "sec", SITE_URL: "https://bounty.crust.trade", ...more };
  const sent = [];
  const github = async (url, opt) => {
    if (!url.endsWith("/access_token")) return Response.json({ id: 2, login: "ann" });
    sent.push(JSON.parse(opt.body).redirect_uri);
    return Response.json({ access_token: "tok" });
  };
  return { sent, server: createServer({ board, claims: createClaims({ board, env, fetch: github, allowLocalLedger: true }) }) };
}

test("contribute.crust.trade opens its own page and hands sign-in to the main site", async (t) => {
  const base = await listen(t, withClaims().server);
  assert.match((await get(base, "/", HOST)).body, /Contribute to Crust/);
  assert.match((await get(base, "/", { host: "bounty.crust.trade" })).body, /Live Crust/);
  const r = await get(base, "/auth/login?to=contribute", HOST);
  assert.equal(r.status, 302);
  assert.equal(r.headers.location, "https://bounty.crust.trade/auth/login?to=contribute");
  assert.equal((await get(base, "/auth/login?to=https://evil.example", HOST)).headers.location, "https://bounty.crust.trade/auth/login?to=claim");
});

test("with CONTRIBUTE_LOGIN=1 the whole sign-in stays on contribute.crust.trade", async (t) => {
  const { server, sent } = withClaims({ CONTRIBUTE_LOGIN: "1" });
  const base = await listen(t, server);
  const login = await get(base, "/auth/login?to=contribute", HOST);
  const q = new URL(login.headers.location).searchParams;
  assert.equal(q.get("redirect_uri"), "https://contribute.crust.trade/auth/callback");
  const cookie = login.headers["set-cookie"][0].split(";")[0];
  const back = await get(base, "/auth/callback?code=x&state=" + q.get("state"), { ...HOST, cookie });
  assert.equal(back.headers.location, "/contribute");
  assert.deepEqual(sent, ["https://contribute.crust.trade/auth/callback"]);
  const session = back.headers["set-cookie"].find((x) => x.startsWith("__Host-session=")).split(";")[0];
  const bad = await get(base, "/auth/callback?code=x&state=wrong", { ...HOST, cookie });
  assert.equal(bad.headers.location, "/contribute?error=signin");
  const out = (origin) => get(base, "/auth/logout", { ...HOST, cookie: session, origin }, "POST");
  assert.equal((await out("https://contribute.crust.trade")).status, 200);
  assert.equal((await out("https://bounty.crust.trade")).status, 403);
  // Any other host name keeps using the main site's callback.
  const other = await get(base, "/auth/login", { host: "evil.example" });
  assert.equal(new URL(other.headers.location).searchParams.get("redirect_uri"), "https://bounty.crust.trade/auth/callback");
});

test("isPublic derives repo from issue_url when issue_repo is omitted", () => {
  const ledger = {
    repo: "Solizardking/Crust",
    slots: [
      { slot_id: "PUB-1", issue: 25, issue_url: "https://github.com/Solizardking/crust-svm/issues/25", contributor: "alice", status: "active" },
      { slot_id: "PRIV-1", issue: 9, issue_url: "https://github.com/Solizardking/crust-studio/issues/9", contributor: "bob", status: "active" },
    ],
  };
  const people = listContributors(ledger);
  assert.deepEqual(people.map((p) => p.github), ["alice"]);
});

test("isPublicSlot fails closed on contradictory, malformed, or mismatched issue metadata", () => {
  const base = { repo: "Solizardking/Crust" };
  const slots = [
    // Valid /pull/ URL (matches real BTC-EVIDENCE-01)
    slot(436, "validPull", "accepted", { issue_url: "https://github.com/Solizardking/Crust/pull/436" }),
    // Contradiction: public issue_repo + private issue_url -> MUST fail closed
    slot(9, "leak1", "active", { issue_repo: "Solizardking/Crust", issue_url: "https://github.com/Solizardking/crust-studio/issues/9" }),
    // Contradiction: private issue_repo + public issue_url -> MUST fail closed
    slot(10, "leak2", "active", { issue_repo: "Solizardking/crust-studio", issue_url: "https://github.com/Solizardking/Crust/issues/10" }),
    // Malformed issue_url without issue_repo -> MUST fail closed (not fall back to ledger.repo)
    slot(11, "malformed1", "active", { issue_url: "https://evil.example/Solizardking/Crust/issues/11" }),
    slot(12, "malformed2", "active", { issue_url: "https://github.com/Solizardking/crust-studio/issues/12?tab=1" }),
    // Issue number mismatch between issue and issue_url -> MUST fail closed
    slot(13, "mismatchNum", "active", { issue_url: "https://github.com/Solizardking/Crust/issues/999" }),
    // Unknown status -> MUST fail closed (no NaN)
    slot(14, "badStatus", "withdrawn"),
  ];
  const people = listContributors({ ...base, slots });
  assert.deepEqual(people, [
    { github: "validPull", slots: 1, paid: 0, accepted: 1, active: 0, conditional: 0 },
  ]);
});

test("listContributors groups by numeric contributor_id across handle renames and separates distinct IDs", () => {
  const slots = [
    slot(1, "oldhandle", "accepted", { contributor_id: 4242 }),
    slot(2, "newhandle", "active", { contributor_id: 4242 }),
    slot(3, "recycled", "accepted", { contributor_id: 1001 }),
    slot(4, "recycled", "active", { contributor_id: 2002 }),
  ];
  const people = listContributors({ repo: "Solizardking/Crust", slots });
  assert.equal(people.length, 3);
  const renamed = people.find((p) => p.github_id === 4242);
  assert.deepEqual(renamed, { github: "newhandle", github_id: 4242, slots: 2, paid: 0, accepted: 1, active: 1, conditional: 0 });
  const r1 = people.find((p) => p.github_id === 1001);
  const r2 = people.find((p) => p.github_id === 2002);
  assert.equal(r1.accepted, 1);
  assert.equal(r1.active, 0);
  assert.equal(r2.accepted, 0);
  assert.equal(r2.active, 1);
});

test("Python build_contributors.py and JS listContributors agree on adversarial edge-case ledger", () => {
  const syntheticLedger = {
    repo: "Solizardking/Crust",
    updated_at: "2026-12-30T00:00:00Z",
    slots: [
      slot(436, "okPull", "accepted", { contributor_id: 11, issue_url: "https://github.com/Solizardking/Crust/pull/436" }),
      slot(25, "okSvm", "active", { contributor_id: 12, issue_url: "https://github.com/Solizardking/crust-svm/issues/25" }),
      slot(1, "renamedOld", "accepted", { contributor_id: 77 }),
      slot(2, "renamedNew", "active", { contributor_id: 77 }),
      slot(9, "contradict1", "active", { contributor_id: 91, issue_repo: "Solizardking/Crust", issue_url: "https://github.com/Solizardking/crust-studio/issues/9" }),
      slot(10, "contradict2", "active", { contributor_id: 92, issue_repo: "Solizardking/crust-studio", issue_url: "https://github.com/Solizardking/Crust/issues/10" }),
      slot(11, "badUrl", "active", { contributor_id: 93, issue_url: "not-a-url" }),
      slot(12, "wrongNum", "active", { contributor_id: 94, issue_url: "https://github.com/Solizardking/Crust/issues/888" }),
      slot(13, "unknownStatus", "cancelled", { contributor_id: 95 }),
    ],
  };
  const pyOut = JSON.parse(
    execFileSync(
      "python3",
      ["-c", "import json, sys, build_contributors as b; print(json.dumps(b.build_from_data(json.loads(sys.argv[1]), {'bounty_receipts': {}, 'community_entries': []})))", JSON.stringify(syntheticLedger)],
      { cwd: fileURLToPath(new URL("scripts/", ROOT)) }
    )
  );
  const pyMap = Object.fromEntries(
    pyOut.contributors.map((c) => [
      c.github_id || c.github,
      { github: c.github, counts: c.bounties.reduce((acc, b) => ({ ...acc, [b.status]: (acc[b.status] || 0) + 1 }), {}) },
    ])
  );
  const jsMap = Object.fromEntries(
    listContributors(syntheticLedger).map((p) => [
      p.github_id || p.github,
      { github: p.github, counts: Object.fromEntries(["paid", "accepted", "active", "conditional"].filter((k) => p[k]).map((k) => [k, p[k]])) },
    ])
  );
  assert.deepEqual(jsMap, pyMap);
  assert.deepEqual(Object.keys(jsMap).sort(), ["11", "12", "77"]);
});
