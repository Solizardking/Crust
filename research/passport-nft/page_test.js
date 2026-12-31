// Drives crust.trade/mint in a real browser: a stand-in wallet with a throwaway key, and a stand-in for Devnet. Nothing leaves this machine.
//   python3 -m studio --port 8793 --site landing      and then      node research/passport-nft/page_test.js http://127.0.0.1:8793
const {chromium} = require("playwright"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const site = process.argv[2], root = path.resolve(__dirname, "../.."), run = JSON.parse(fs.readFileSync(path.join(__dirname, "evidence/core-local.json")));
const first = run.steps[0], GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", CORE = run.program;
(async () => {
  const browser = await chromium.launch();
  const open = async (mode = {}) => {
    const page = await browser.newPage({viewport: {width: 1280, height: 900}}), calls = [], errors = [];
    page.on("pageerror", e => errors.push(String(e)));
    page.on("console", m => m.type() === "error" && !/Failed to load resource/.test(m.text()) && errors.push(m.text()));
    await page.route("https://api.devnet.solana.com/**", async route => {
      const {method, params} = route.request().postDataJSON();
      calls.push([method, params]);
      if (mode.down === method) return route.abort();
      const answer = {getGenesisHash: mode.genesis || GENESIS, getLatestBlockhash: {value: {blockhash: GENESIS}}, simulateTransaction: {value: {err: mode.poor ? "AccountNotFound" : null}}, sendTransaction: "sig",
        getSignatureStatuses: {value: [{err: null, confirmationStatus: "finalized"}]}, getAccountInfo: {context: {slot: 7}, value: mode.gone ? null : {owner: CORE, data: [Buffer.from(mode.account || first.account, "hex").toString("base64"), "base64"]}}}[method];
      await route.fulfill({status: 200, headers: {"access-control-allow-origin": "*"}, contentType: "application/json", body: JSON.stringify({jsonrpc: "2.0", id: 1, result: answer})});
    });
    await page.addInitScript(({refuse, tamper}) => {
      const LETTERS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
      const text = bytes => { let n = 0n, s = ""; for (const b of bytes) n = n * 256n + BigInt(b); while (n) { s = LETTERS[Number(n % 58n)] + s; n /= 58n; } return s; };
      const wallet = {name: "Test wallet", version: "1.0.0", chains: ["solana:devnet"], accounts: [], features: {}};
      wallet.features["standard:connect"] = {connect: async () => {
        wallet.pair ||= await crypto.subtle.generateKey({name: "Ed25519"}, false, ["sign", "verify"]);
        return {accounts: [{address: text(new Uint8Array(await crypto.subtle.exportKey("raw", wallet.pair.publicKey))), chains: ["solana:devnet"]}]};
      }};
      wallet.features["solana:signTransaction"] = {signTransaction: async ({transaction}) => {
        if (refuse) throw new Error("no");
        const all = transaction.slice(); if (tamper) all[all.length - 1] ^= 1;
        all.set(new Uint8Array(await crypto.subtle.sign({name: "Ed25519"}, wallet.pair.privateKey, all.subarray(129))), 1);
        return [{signedTransaction: all}];
      }};
      addEventListener("wallet-standard:app-ready", e => e.detail.register(wallet));
    }, mode);
    await page.goto(site + "/mint"); await page.waitForFunction(() => !document.getElementById("go").disabled);
    return {page, calls, errors, said: () => page.textContent("#say"), verdict: () => page.textContent("#found")};
  };
  const mint = async p => { await p.page.click("#go"); await p.page.click("#wallet-list button"); await p.page.waitForFunction(() => /Mint/.test(document.getElementById("go").textContent)); await p.page.click("#go"); await p.page.waitForFunction(() => /Mint/.test(document.getElementById("go").textContent) && document.getElementById("say").textContent && !document.getElementById("go").disabled); };
  const sent = p => p.calls.filter(c => c[0] === "sendTransaction").length;

  let p = await open(); await mint(p);
  assert.match(await p.said(), /^Your card is on Devnet: /); assert.equal(sent(p), 1); assert.match(await p.verdict(), /This is a copy/);
  const raw = Buffer.from(p.calls.find(c => c[0] === "sendTransaction")[1][0], "base64");
  assert.equal(raw[0], 2); assert.ok(raw.subarray(1, 65).some(Boolean) && raw.subarray(65, 129).some(Boolean)); assert.ok(raw.length <= 1232); assert.ok(raw.includes("/cards/" + run.card + ".json"));
  assert.deepEqual(p.errors, []); await p.page.close();

  for (const [mode, words, count] of [[{refuse: 1}, /did not sign/, 0], [{tamper: 1}, /changed the transaction/, 0], [{poor: 1}, /needs a little Devnet SOL/, 0], [{genesis: CORE}, /not Devnet/, 0], [{down: "simulateTransaction"}, /did not answer/, 0],
    [{down: "sendTransaction"}, /check this address/, 1], [{gone: 1}, /Your card is on Devnet/, 1]]) {
    p = await open(mode); await mint(p); assert.match(await p.said(), words, JSON.stringify(mode)); assert.equal(sent(p), count, JSON.stringify(mode)); await p.page.close();
  }

  // Checking: the page's issuer is Crust's Devnet wallet, so the local test's card is a copy until its minter is that wallet.
  const issuer = JSON.parse(fs.readFileSync(path.join(root, "site/cards/issued.json"))).networks.devnet.issuer;
  const key = Buffer.from((n => { let v = 0n; for (const c of n) v = v * 58n + BigInt("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".indexOf(c)); return v.toString(16).padStart(64, "0"); })(issuer), "hex").toString("hex");
  const mine = first.account.slice(0, 68) + key + first.account.slice(132);
  for (const [account, words] of [[mine, /This is an original/], [first.account, /This is a copy/], [mine + "00", /can’t confirm/], [run.steps[8].account, /differ/]]) {
    p = await open({account}); await p.page.fill("#address", CORE); await p.page.click("#check button"); await p.page.waitForSelector("#found h3"); assert.match(await p.verdict(), words); assert.doesNotMatch(await p.page.innerText("#found"), /null|undefined/); await p.page.close();
  }
  p = await open({gone: 1}); await p.page.fill("#address", CORE); await p.page.click("#check button"); await p.page.waitForSelector("#found .bad"); assert.match(await p.verdict(), /no account/);

  // Your own files: a pair that belongs together is taken, two that don't are refused.
  const index = JSON.parse(fs.readFileSync(path.join(root, "site/cards/index.json"))), [a, b] = Object.values(index.cards), f = x => path.join(root, "site/cards", x);
  await p.page.click(".steps summary"); await p.page.setInputFiles("#own", [f(a.card + ".json"), f(b.art + ".svg")]); await p.page.waitForSelector("#say.bad"); assert.match(await p.said(), /not one card/);
  await p.page.setInputFiles("#own", [f(b.card + ".json"), f(b.art + ".svg")]); await p.page.waitForFunction(() => /Before you mint/.test(document.getElementById("say").textContent));
  await browser.close(); console.log("ok: 1 mint, 7 failures, 5 checks, 2 file choices");
})().catch(e => { console.error(e); process.exit(1); });
