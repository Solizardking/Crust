// One visit to the page of scripts/passport_mainnet.py, with a stand-in for Backpack that has a test key. Started by rehearsal.py.
const {chromium} = require("playwright"), [, , url, mode, seed, address] = process.argv;
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({viewport: {width: Number(process.env.WIDTH || 1280), height: 900}}), errors = [];
  page.on("pageerror", e => errors.push(String(e)));
  page.on("console", m => m.type() === "error" && !/Failed to load resource|favicon/.test(m.text()) && errors.push(m.text()));
  await page.addInitScript(({mode, seed, address}) => {
    const wallet = {name: "Backpack", version: "1.0.0", chains: ["solana:mainnet"], accounts: [], features: {}};
    wallet.features["standard:connect"] = {connect: async () => ({accounts: [{address, chains: ["solana:mainnet"]}]})};
    wallet.features["solana:signTransaction"] = {signTransaction: async ({transaction}) => {
      if (mode === "refuse") throw new Error("no");
      const der = Uint8Array.from(("302e020100300506032b657004220420" + seed).match(/../g), x => parseInt(x, 16)), key = await crypto.subtle.importKey("pkcs8", der, {name: "Ed25519"}, false, ["sign"]);
      const all = transaction.slice(); if (mode === "tamper") all[all.length - 1] ^= 1;
      all.set(new Uint8Array(await crypto.subtle.sign({name: "Ed25519"}, key, all.subarray(129))), 1);
      return [{signedTransaction: all}];
    }};
    addEventListener("wallet-standard:app-ready", e => e.detail.register(wallet));
  }, {mode, seed, address});
  const idle = () => page.waitForFunction(() => { const go = document.getElementById("go"), say = document.getElementById("say"); return say.className || (go.textContent !== "Working…" && !go.disabled && say.textContent); }, null, {timeout: 60000});
  await page.goto(url); await page.waitForFunction(() => !document.getElementById("go").disabled);
  await page.click("#go"); await idle();
  if (process.env.SHOT) await page.screenshot({path: process.env.SHOT, fullPage: true});
  if (/^Sign and pay/.test(await page.textContent("#go")) && !(await page.getAttribute("#say", "class"))) {
    await page.click("#go"); await page.waitForTimeout(300); await idle();
    if (mode === "reload") { await page.reload(); await page.waitForFunction(() => document.getElementById("say").className); if (await page.isVisible("#go")) throw new Error("it offers a second mint"); }
  }
  const text = await page.textContent("#say");
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error("the page scrolls sideways");
  if (errors.length) throw new Error(errors.join("\n"));
  await browser.close(); console.log(text);
})().catch(e => { console.error(e); process.exit(1); });
