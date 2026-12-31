// node research/amm-pool/browser_check.cjs LOCAL_NODE POOL.json KEY.json SITE_DIR [PICTURES]
// The real page in Chromium against a private node on this machine. Only three things are replaced: the address of the node, the name of
// the network and the wallet extension (a test wallet that signs with KEY.json, a throwaway key of that private node).
const {chromium} = require("playwright"), crypto = require("node:crypto"), fs = require("node:fs"), http = require("node:http"), path = require("node:path");
const [node, poolFile, keyFile, site, pictures] = process.argv.slice(2);
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(node)) throw new Error("a node on this machine only");
const DEVNET = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", pool = {...JSON.parse(fs.readFileSync(poolFile)), network: "devnet", genesis: DEVNET};
const secret = Buffer.from(JSON.parse(fs.readFileSync(keyFile))), key = crypto.createPrivateKey({key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"), secret.subarray(0, 32)]), format: "der", type: "pkcs8"});
const TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".woff2": "font/woff2"};
const CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' https://api.devnet.solana.com; base-uri 'none'; frame-ancestors 'none'; form-action 'none'";
const checks = [], check = (name, ok, extra = "") => { checks.push(!!ok); console.log(`${ok ? "ok  " : "FAIL"} ${name}${ok ? "" : " " + extra}`); };
const local = async (method, ...params) => (await (await fetch(node, {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify({jsonrpc: "2.0", id: 1, method, params})})).json()).result;

(async () => {
  const server = http.createServer((request, reply) => {
    const file = path.join(site, /^\/(\?|$)/.test(request.url) ? "amm-swap.html" : path.normalize(request.url.split("?")[0]));
    if (request.url === "/amm-pool.json") return reply.writeHead(200, {"content-type": TYPES[".json"]}).end(JSON.stringify(server.config || pool));
    if (!fs.existsSync(file)) return reply.writeHead(404).end();
    reply.writeHead(200, {"content-type": TYPES[path.extname(file)], "content-security-policy": CSP}).end(fs.readFileSync(file));
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  const base = `http://127.0.0.1:${server.address().port}/`, browser = await chromium.launch(), crossed = [];

  async function open({wallet = true, refuse = false, upset = null, size = {width: 1280, height: 900}, address, link = ""} = {}) {
    const context = await browser.newContext({viewport: size, deviceScaleFactor: 2}), page = await context.newPage(), errors = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", line => { if (line.type() === "error" && !/Failed to load resource/.test(line.text())) errors.push(line.text()); });
    page.sent = [];
    await context.route(url => !url.href.startsWith(base), async route => {
      const request = route.request();
      if (!request.url().startsWith("https://api.devnet.solana.com")) { crossed.push(request.url()); return route.abort(); }
      if (request.method() === "OPTIONS") return route.fulfill({status: 204, headers: {"access-control-allow-origin": "*", "access-control-allow-headers": "*"}});
      const body = request.postDataJSON(), headers = {"access-control-allow-origin": "*"};
      page.sent.push(body.method);
      const odd = page.upset && page.upset(body);
      if (odd) return odd === "down" ? route.abort() : route.fulfill({status: 200, headers, json: {jsonrpc: "2.0", id: 1, result: {}}, ...odd});
      if (body.method === "getGenesisHash") return route.fulfill({headers, json: {jsonrpc: "2.0", id: 1, result: DEVNET}});
      const answer = await fetch(node, {method: "POST", headers: {"content-type": "application/json"}, body: request.postData()});
      return route.fulfill({headers, json: await answer.json()});
    });
    page.upset = upset;
    if (wallet) {
      await page.exposeFunction("signForTest", (message, no) => no ? null : crypto.sign(null, Buffer.from(message), key).toString("base64"));
      await page.addInitScript(({address, refuse}) => {
        const account = {address, publicKey: new Uint8Array(32), chains: ["solana:devnet"], features: ["solana:signTransaction"]};
        const one = {version: "1.0.0", name: "Test wallet", icon: "data:,", chains: ["solana:devnet"], accounts: [account], features: {
          "standard:connect": {version: "1.0.0", connect: async () => ({accounts: [account]})},
          "solana:signTransaction": {version: "1.0.0", supportedTransactionVersions: ["legacy"], signTransaction: async ({transaction, chain}) => {
            if (chain !== "solana:devnet" || transaction[0] !== 1) throw new Error("odd request");
            const found = await window.signForTest(Array.from(transaction.slice(65)), refuse);
            if (!found) throw new Error("User rejected the request.");
            const signed = transaction.slice(); signed.set(Uint8Array.from(atob(found), c => c.charCodeAt(0)), 1);
            return [{signedTransaction: signed}];
          }}}};
        const announce = api => api.register(one);
        addEventListener("wallet-standard:app-ready", event => announce(event.detail));
        dispatchEvent(new CustomEvent("wallet-standard:register-wallet", {detail: announce}));
      }, {address: address || pool.payer, refuse});
    }
    page.errors = errors;
    await page.goto(base + link);
    return page;
  }
  const text = (page, id) => page.locator(`#${id}`).innerText(), message = (page, words) => page.waitForFunction(words => document.getElementById("message").textContent.includes(words), words, {timeout: 40000}).then(() => true, () => false);
  const connect = async page => { await page.click("#connect"); await page.click("#wallet-list button"); await page.waitForFunction(() => document.getElementById("first-has").textContent.startsWith("You have")); };
  const number = text => Number(text.replace(/[^\d.]/g, "")), reserves = async () => { const data = Buffer.from((await local("getAccountInfo", pool.pool, {encoding: "base64", commitment: "confirmed"})).value.data[0], "base64"); return [data.readBigUInt64LE(176), data.readBigUInt64LE(184)]; };
  const picture = async (page, name) => { if (pictures) await page.screenshot({path: path.join(pictures, `${name}.png`), fullPage: true}); };

  await Promise.all([
    (async () => {
      for (const [link, amount, first] of [["?pay=tUSD&amount=150", "150", "tUSD"], ["?pay=tSOL&amount=2.5", "2.5", "tSOL"], ["?pay=%3Cb%3E&amount=1e9", "", "tSOL"]]) {
        const page = await open({link});
        await page.waitForFunction(() => document.getElementById("x").textContent !== "–");
        const shown = await page.evaluate(() => [document.getElementById("first").value, document.getElementById("first").closest(":has(b, select, strong, span)").innerText]);
        check(`a link fills in ${first} ${amount || "nothing"} and asks nothing of the wallet`, shown[0] === amount && shown[1].includes(first) && !page.sent.includes("sendTransaction") && !page.errors.length, JSON.stringify([shown, page.errors]));
      }
    })(),
    (async () => {
      const page = await open();
      await page.waitForFunction(() => document.getElementById("x").textContent !== "–");
      check("the pool is shown before a wallet is there", (await text(page, "go")) === "Connect wallet" && /1 tSOL = [\d.]+ tUSD/.test(await text(page, "price")));
      await connect(page);
      check("the wallet is connected and empty", (await text(page, "first-has")) === "You have 0");
      await page.click("#tokens");
      check("test tokens arrive", await message(page, "You have your test tokens."), await text(page, "message"));
      check("1,000 of the first token", (await text(page, "first-has")) === "You have 1,000", await text(page, "first-has"));
      await picture(page, "amm-swap-connected");
      let before = await reserves();
      await page.fill("#first", "2.5");
      const wanted = number(await text(page, "second"));
      check("a quote before the trade", wanted > 100 && (await text(page, "details")).includes("Price impact"));
      await picture(page, "amm-swap-quote");
      await page.click("#go");
      check("the swap goes through", await message(page, "Swapped."), await text(page, "message"));
      await picture(page, "amm-swap-done");
      let after = await reserves();
      const moved = after.map((value, i) => value - before[i]), paid = moved.find(value => value > 0n), got = -moved.find(value => value < 0n);
      check("the chain moved exactly what the page promised", paid === 2_500_000n && Number(got) / 1e6 === wanted, `${paid} ${got} ${wanted}`);
      check("the balance follows", (await text(page, "first-has")) === "You have 997.5");
      await page.click("#turn"); await page.fill("#first", "10"); await page.click("#go");
      check("the other direction too", await message(page, "Swapped."), await text(page, "message"));
      await page.click("#tab-add"); await page.fill("#first", "100"); await page.click("#go");
      check("add to the pool", await message(page, "Added to the pool."), await text(page, "message"));
      check("the share is above nothing", number(await text(page, "share")) > 0);
      await page.click("#tab-remove");
      const shares = number(await text(page, "first-has"));
      await page.fill("#first", String(shares)); await picture(page, "amm-swap-remove"); await page.click("#go");
      check("take everything out", shares > 0 && await message(page, "Taken out."), await text(page, "message"));
      check("no shares left", (await text(page, "first-has")) === "You have 0");
      await page.click("#tab-swap"); await page.fill("#first", "999999");
      check("more than the wallet has", await page.locator("#go").isDisabled() && (await text(page, "go")).startsWith("Not enough"));
      for (const odd of ["abc", "-1", "1e5", "0", "0.0000001", "99999999999999999999", "1.2.3"]) { await page.fill("#first", odd); if (!await page.locator("#go").isDisabled()) check(`refuses ${odd}`, false); }
      // Somebody else trades between the quote and the click: the limit holds, and the page says so.
      await page.fill("#first", "1");
      page.upset = body => body.method === "simulateTransaction" ? {json: {jsonrpc: "2.0", id: 1, result: {value: {err: {InstructionError: [1, {Custom: 103}]}}}}} : null;
      page.sent.length = 0; await page.click("#go");
      check("a moved price is said, and nothing is signed or sent", await message(page, "price moved further") && !page.sent.includes("sendTransaction"));
      page.upset = body => body.method === "getGenesisHash" ? {json: {jsonrpc: "2.0", id: 1, result: "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"}} : null;
      page.sent.length = 0; await page.click("#go");
      check("another network is refused before signing", await message(page, "RPC node genesis hash does not match Solana Devnet") && !page.sent.includes("simulateTransaction") && !page.sent.includes("sendTransaction"));
      page.upset = () => "down"; await page.click("#go");
      check("no answer from the node", await message(page, "did not answer"));
      page.upset = () => ({status: 429, json: {}}); await page.click("#go");
      check("a busy node", await message(page, "busy"));
      check("no error in the page", !page.errors.length, page.errors.join(" | "));
    })(),
    (async () => {
      const page = await open({refuse: true});
      await connect(page); page.sent.length = 0; await page.click("#tokens");
      check("a refused signature sends nothing", await message(page, "You did not sign. Nothing was sent.") && !page.sent.includes("sendTransaction"));
    })(),
    (async () => {
      const page = await open({address: "SysvarC1ock11111111111111111111111111111111"});
      await page.click("#connect"); await page.click("#wallet-list button"); await page.waitForTimeout(1500); page.sent.length = 0; await page.click("#tokens");
      check("a wallet without SOL hears it", await message(page, "needs a little Devnet SOL"));
    })(),
    (async () => {
      const page = await open({wallet: false, size: {width: 390, height: 844}});
      await page.waitForFunction(() => document.getElementById("x").textContent !== "–");
      check("nothing runs off a phone's side", await page.evaluate(() => document.documentElement.scrollWidth <= 390 && [...document.querySelectorAll("body *:not(.skip)")].every(one => one.getBoundingClientRect().right <= 390.5)));
      await picture(page, "amm-swap-phone");
      await page.click("#connect");
      check("no wallet: the page says what to do", await message(page, "No Solana Devnet wallet found"));
      await page.locator("#tab-swap").focus(); await page.keyboard.press("ArrowRight");
      check("the tabs work with the keyboard", await page.evaluate(() => document.activeElement.id === "tab-add" && document.activeElement.getAttribute("aria-selected") === "true"));
      await page.keyboard.press("Tab"); await page.keyboard.type("5");
      check("then the amount", await page.inputValue("#first") === "5" && number(await text(page, "second")) > 0);
      const nameless = await page.evaluate(() => [...document.querySelectorAll("button,input,select,a")].filter(one => !(one.getAttribute("aria-label") || one.textContent.trim() || (one.labels && one.labels.length) || one.querySelector("img[alt]"))).map(one => one.outerHTML));
      check("every control has a name", !nameless.length, nameless.join());
    })(),
    (async () => {
      const page = await open({wallet: false, upset: body => body.method === "getMultipleAccounts" ? {json: {jsonrpc: "2.0", id: 1, result: {value: [{owner: "11111111111111111111111111111111", data: ["", "base64"]}, null]}}} : null});
      await page.waitForFunction(() => /not where/.test(document.getElementById("go").textContent));
      check("a pool of another program is not shown", (await text(page, "x")) === "–" && await page.locator("#go").isDisabled());
    })(),
  ]);
  server.config = {schema: "crust/amm-pool/v1", network: null};
  const page = await open({wallet: false});
  await page.waitForFunction(() => /not on Devnet yet/.test(document.getElementById("go").textContent));
  check("before the pool exists the page says so", (await text(page, "x")) === "–" && !page.sent.length && await page.locator("#tokens").isDisabled());
  check("the page talks to nobody else", !crossed.length, crossed.join());
  await browser.close(); server.close();
  console.log(`${checks.filter(Boolean).length}/${checks.length}`);
  process.exit(checks.every(Boolean) ? 0 : 1);
})().catch(error => { console.error(error); process.exit(1); });
