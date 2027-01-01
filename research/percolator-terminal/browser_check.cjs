// node research/percolator-terminal/browser_check.cjs [FOLDER FOR PICTURES] [--live]
// The real page in Chromium, with its real content policy. The status service is played by this file, so every state can be seen: open, closed,
// old, broken, away. With --live the pictures show today's real answers, read once before the browser starts.
const {chromium} = require("playwright"), {execFileSync} = require("node:child_process"), fs = require("node:fs"), http = require("node:http"), path = require("node:path");
const ROOT = path.resolve(__dirname, "../.."), SITE = path.join(ROOT, "site"), PAGE = "percolator-terminal-preview.html", SERVICE = "https://crust-stack-status-production.up.railway.app/api/stack/";
const pictures = process.argv.slice(2).find(a => !a.startsWith("--")), live = process.argv.includes("--live");
const TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".woff2": "font/woff2"};
const CSP = execFileSync("python3", ["-B", "-c", `from studio import gateway; print(gateway._csp('/${PAGE}'))`], {cwd: ROOT, encoding: "utf8"}).trim();
const checks = [], check = (name, ok, extra = "") => { checks.push(!!ok); console.log(`${ok ? "ok  " : "FAIL"} ${name}${ok ? "" : " " + extra}`); };
const XSS = "<img src=x onerror=window.__xss=1>";

// Answers in the shape of the real service, with made-up numbers.
function answers(now = Math.floor(Date.now() / 1000), {state = "open", age = 6} = {}) {
  const head = {schema: "crust/stack-status/v1", as_of: now, stale_after_seconds: 60}, tick = now - now % 15;
  const market = {state, observed_at: now, price_age_seconds: age, price_age_limit_seconds: 30, price_in_force: {value: "60398852", decimals: 6}, source: {name: "Chainlink SOL/USD", confidence: null}};
  const window = {full: true, open_share: 99.84, sampled: 5760, scheduled: 5760, missing: 0, price_age_seconds: {p50: 10, p95: 17}, operator_fees_lamports: "200000000"};
  const rows = Array.from({length: 240}, (_, i) => [tick - (239 - i) * 15, i === 100 ? "refused" : "open", i === 100 ? 21 : null, i === 150 ? null : 3 + i % 15]);
  return {"status": {...head, market, windows: {"1h": window, "24h": window}, operator: {lamports: "900000000", may: "pay fees", may_not: XSS}},
    "markets/sol-usd": {...head, recent: {every_seconds: 15, rows}},
    "venues/imperial": {...head, venue: {status: "live", observed_at: now, market: {mid: "60.4645", mark: "60.4600", index: "60.4800", funding_percent_per_hour: "0.001208", halted: false, open: [{usd: "1000", long: {total_usd: "0.14"}, short: null}]}}}};
}

(async () => {
  const real = live ? Object.fromEntries(await Promise.all(Object.keys(answers()).map(async p => [p, await (await fetch(SERVICE + p)).json()]))) : null;
  const server = http.createServer((request, reply) => {
    const file = path.join(SITE, path.normalize(decodeURIComponent(request.url.split("?")[0])));
    if (!file.startsWith(SITE) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return reply.writeHead(404).end();
    reply.writeHead(200, {"content-type": TYPES[path.extname(file)] || "application/octet-stream", "content-security-policy": CSP}).end(fs.readFileSync(file));
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  const base = `http://127.0.0.1:${server.address().port}/`, browser = await chromium.launch();

  async function open({service = answers(), data = true, width = 1280, height = 900, scale = 1} = {}) {
    const context = await browser.newContext({viewport: {width, height}, deviceScaleFactor: scale, reducedMotion: "reduce"}), page = await context.newPage();
    page.errors = []; page.asked = []; page.service = service;
    page.on("pageerror", e => page.errors.push(e.message));
    page.on("console", m => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) page.errors.push(m.text()); });
    await context.route(url => !url.href.startsWith(base), route => {
      const r = route.request();
      page.asked.push(`${r.method()} ${r.url()} ${r.postData() || ""}`.trim());
      const body = page.service && page.service[r.url().slice(SERVICE.length)];
      return r.url().startsWith(SERVICE) && body ? route.fulfill({status: 200, contentType: "application/json", headers: {"access-control-allow-origin": "*"}, body: typeof body === "string" ? body : JSON.stringify(body)}) : route.abort();
    });
    if (!data) await context.route(base + "terminal-data.json", r => r.fulfill({status: 500, body: ""}));
    await page.goto(base + PAGE);
    await page.waitForFunction(() => document.getElementById("s-state").textContent !== "Loading" && !/^Loading/.test(document.getElementById("p-story").textContent));
    page.text = id => page.locator(`#${id}`).innerText();
    page.pick = id => page.locator(`#m-${id}`).click();
    return page;
  }

  {
    const p = await open();
    check("open market: state, price, age", await p.text("s-state") === "Open" && await p.text("s-price") === "$60.39" && await p.text("s-age") === "6 s of 30");
    check("no confidence is said, not filled in", await p.text("s-confidence") === "none given");
    check("the position is worked out in whole numbers", await p.text("o-value") === "$603.99" && /^It would fit/.test(await p.text("o-say")), await p.text("o-value"));
    await p.fill("#size", "100");
    check("too little money is refused", /refused\. \$5,039\.88/.test(await p.text("o-say")), await p.text("o-say"));
    for (const bad of ["-1", "1e9", "", "0", "1.1234567"]) { await p.fill("#size", bad); check(`size ${JSON.stringify(bad)} gives no value`, await p.text("o-value") === "–"); }
    const breaks = await p.evaluate(() => (document.querySelector("#plot path.line").getAttribute("d").match(/M/g) || []).length);
    check("a missing reading is a gap in the line", breaks === 237, String(breaks));
    check("a closed reading has its own mark", await p.locator("#plot circle.closed").count() === 1);
    for (const [value, rows] of [["15", 60], ["30", 120], ["60", 240]]) {
      await p.click(`#ranges [data-value="${value}"]`); await p.click("#as-table");
      check(`${value} minutes has ${rows} readings`, await p.locator("#table tbody tr").count() === rows);
      await p.click("#as-table");
    }
    await p.click("#t-operator");
    check("measured and estimated are named apart", /Measured: has\s*0\.9000 SOL/.test(await p.text("p-operator")) && /Estimate: lasts at yesterday's pace\s*about 4\.5 days/.test(await p.text("p-operator")));
    check("text of a server stays text", (await p.text("p-operator")).includes(XSS) && !(await p.evaluate(() => window.__xss)));
    await p.click("#t-proof");
    check("M32 and M34 have the right counts", /240 different, each in 2 program files/.test(await p.locator("#e-m32").evaluate(e => e.textContent)) && /720 of 480 different stories/.test(await p.locator("#e-m34").evaluate(e => e.textContent)));
    await p.click("#t-settle");
    const settle = await p.text("p-settle");
    check("Crust402 says what was not run", /One test payment[^]*NOT RUN/.test(settle) && /Is the test route up\?[^]*NOT CHECKED/.test(settle) && /Real money[^]*NO-GO/.test(settle) && !/verified|live\b/i.test(settle), settle);
    await p.click("#t-proof");
    check("no receipt calls itself verified", !/verified|audited|secure/i.test(await p.text("p-proof")));
    await p.pick("btc");
    check("a market that is not there has no numbers", await p.text("s-state") === "Not supported" && await p.text("s-price") === "–" && /Not supported/.test(await p.text("plot")) && await p.text("o-value") === "–");
    await p.pick("imperial");
    check("Imperial is named as real money", /real money/.test(await p.text("s-network")) && await p.text("s-price") === "$60.46");
    await p.pick("recorded");
    check("recorded prices are named as recorded, and give no position", /Recorded, not live/.test(await p.text("s-state")) && await p.text("s-price") === "–" && /Pyth 132 of 240, Chainlink 36 of 240/.test(await p.text("note")) && await p.text("o-value") === "–", await p.text("note"));
    await p.pick("local");
    await p.click("#t-story");
    for (let i = 0; i < 8; i++) { if (/DIFFERENT/.test(await p.text("step-table"))) check("story", false); await p.click("#next"); }
    check("the story walks to its end", /Everybody takes their money out/.test(await p.text("step-what")) && await p.locator("#next").isDisabled());
    check("only reading, and only from the status service", p.asked.length > 0 && p.asked.every(a => a.startsWith("GET " + SERVICE)), p.asked.find(a => !a.startsWith("GET " + SERVICE)));
    check("no error in the console", p.errors.length === 0, p.errors.join());
    check("no wallet, and no button that trades", !(await p.evaluate(() => /window\.solana|signTransaction|sendTransaction/.test(document.documentElement.outerHTML))) && !/connect|place order|^buy$|^sell$/im.test((await p.locator("button").allInnerTexts()).join("\n")));
    await p.context().close();
  }
  {
    const p = await open();
    await p.click("#t-pay");
    await p.click("#b-deliver"); check("no report before it was paid", /no receipt for exactly this quote/.test(await p.text("q-say")));
    await p.fill("#pay", "251"); await p.click("#b-pay"); check("another amount is refused", /another amount/.test(await p.text("q-say")));
    await p.fill("#pay", "250"); await p.click("#b-pay"); check("the simulated payment makes a receipt", /Simulated/.test(await p.text("q-say")) && /not handed over yet/.test(await p.text("q-receipts")) && await p.text("q-left") === "750");
    await p.click("#b-pay"); check("paid twice is refused", /used before/.test(await p.text("q-say")) && await p.text("q-left") === "750");
    await p.click("#b-deliver"); check("then the report is handed over", /handed over/.test(await p.text("q-say")));
    await p.click("#b-deliver"); check("but only once", /already delivered/.test(await p.text("q-say")));
    for (const words of [/Simulated\./, /Simulated\./, /more than one payment may be/]) { await p.click("#b-next"); await p.click("#b-pay"); check(`next quote: ${words.source}`, words.test(await p.text("q-say")), await p.text("q-say")); }
    await p.click("#b-next"); await p.click("#b-pay"); check("the permission ends", /more than the permission has left/.test(await p.text("q-say")), await p.text("q-say"));
    check("paying asks no server", p.asked.every(a => a.startsWith("GET " + SERVICE)) && p.errors.length === 0);
    await p.context().close();
  }
  for (const [name, options, wanted] of [["closed", {service: answers(undefined, {state: "stale", age: 42})}, "Paused, price too old"], ["old answer", {service: answers(Math.floor(Date.now() / 1000) - 3600)}, "Not available"],
    ["broken answer", {service: {"status": "{", "markets/sol-usd": "[]", "venues/imperial": "null"}}, "Not available"], ["no service", {service: null}, "Not available"], ["nothing at all", {service: null, data: false}, "Not available"]]) {
    const p = await open(options), gone = name !== "closed";
    check(`${name}: ${wanted}`, await p.text("s-state") === wanted, await p.text("s-state"));
    check(`${name}: no position`, await p.text("o-value") === "–" && /would refuse/.test(await p.text("o-say")));
    if (gone) check(`${name}: no price, no line`, await p.text("s-price") === "–" && /Not available/.test(await p.text("plot")) && await p.locator("#plot path").count() === 0);
    if (name === "nothing at all") check("nothing at all: the story says so", /Not available/.test(await p.text("p-story")));
    check(`${name}: no error`, p.errors.length === 0, p.errors.join());
    await p.context().close();
  }
  {
    const p = await open(), at = () => p.evaluate(() => document.activeElement.id);
    await p.keyboard.press("Tab"); check("the first stop is the skip link", await p.evaluate(() => document.activeElement.className) === "skip");
    await p.keyboard.press("/"); check("/ goes to the search", await at() === "search");
    await p.keyboard.type("eth"); check("the search finds by ticker", await p.locator("[role=option]").count() === 1);
    await p.keyboard.press("Enter"); check("Enter chooses it", await p.text("s-state") === "Not supported" && await at() === "list");
    await p.keyboard.press("Escape"); await p.keyboard.press("ArrowDown"); check("arrows move through the markets, round and round", /SOL \/ USD/.test(await p.text("h-chart")) && await p.text("s-state") === "Open");
    await p.fill("#search", "zzz"); check("nothing found is said", await p.locator("#none").isVisible()); await p.fill("#search", "");
    await p.focus("#plot"); await p.keyboard.press("ArrowLeft"); check("arrows read the chart", /UTC\s+\d+ s, open/.test(await p.text("reading")), await p.text("reading"));
    await p.focus("#t-story"); await p.keyboard.press("ArrowRight"); check("arrows move through the tabs", await at() === "t-proof" && await p.locator("#p-proof").isVisible() && !(await p.locator("#p-story").isVisible()));
    await p.focus("#series [aria-selected=true]"); await p.keyboard.press("ArrowRight"); check("and through the charts", /Not enough readings|only what this page/i.test(await p.text("plot") + await p.text("note")));
    await p.context().close();
  }
  for (const [width, height] of [[1280, 900], [820, 1180], [390, 844], [320, 640]]) {
    const p = await open({width, height, scale: pictures ? 2 : 1, service: real || answers()});
    for (const m of ["crust", "recorded", "imperial", "local", "btc"]) {
      await p.pick(m);
      for (const t of ["story", "proof", "activity", "operator", "settle", "guide"]) { await p.click(`#t-${t}`); if (t === "proof") await p.evaluate(() => document.querySelectorAll("details").forEach(d => { d.open = true; }));
        const wide = await p.evaluate(() => document.documentElement.scrollWidth); if (wide > width) check(`${width}: ${m}, ${t} fits`, false, String(wide)); }
    }
    check(`${width}: every market and tab fits`, true);
    const small = await p.evaluate(() => [...document.querySelectorAll("main button, main input:not([type=radio]), main [role=option]")].filter(b => b.offsetParent && b.getBoundingClientRect().height < (innerWidth <= 760 ? 40 : 34)).map(b => b.id || b.textContent));
    check(`${width}: nothing is too small to hit`, small.length === 0, small.join());
    if (pictures) {
      await p.pick("crust"); await p.click("#t-story"); await p.evaluate(() => { document.querySelectorAll("details").forEach(d => { d.open = false; }); scrollTo(0, 0); });
      await p.screenshot({path: path.join(pictures, `terminal-${width}.png`), fullPage: width < 1280});
      if (width === 1280) { await p.pick("recorded"); await p.click("#t-pay"); await p.click("#b-pay"); await p.click("#t-proof"); await p.click("#e-m34 summary"); await p.screenshot({path: path.join(pictures, "terminal-1280-receipts.png"), fullPage: true}); }
    }
    check(`${width}: no error`, p.errors.length === 0, p.errors.join());
    await p.context().close();
  }
  await browser.close(); server.close();
  console.log(`${checks.filter(Boolean).length} of ${checks.length}`);
  process.exit(checks.every(Boolean) ? 0 : 1);
})().catch(e => { console.error(e); process.exit(1); });
