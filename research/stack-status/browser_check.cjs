// The page in a real browser, with a service that fails in every way we could think of.
//   node browser_check.cjs http://localhost:8080 [FOLDER FOR PICTURES]
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const [url, pictures] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch(), now = () => Math.floor(Date.now() / 1000);
  const real = await (await fetch(`${url}/api/stack/status`)).json();
  const see = async (name, change, check, size = {width: 1280, height: 900}, changeVenue = null) => {
    const page = await browser.newPage({viewport: size, reducedMotion: "reduce", deviceScaleFactor: pictures ? 2 : 1}), foreign = [];
    page.on("pageerror", error => foreign.push(String(error)));
    page.on("request", request => { if (!request.url().startsWith(url)) foreign.push(request.url()); });
    if (change) await page.route("**/api/stack/status", route => {
      const answer = change(structuredClone({...real, as_of: now()}));
      return answer === null ? route.abort() : route.fulfill(typeof answer === "number" ? {status: answer, body: "{}"} : {status: 200, contentType: "application/json", body: typeof answer === "string" ? answer : JSON.stringify(answer)});
    });
    if (changeVenue) await page.route("**/api/stack/venues/imperial", async route => {
      const answer = await (await route.fetch()).json();
      return route.fulfill({json: {...answer, venue: changeVenue(answer.venue)}});
    });
    await page.goto(url, {waitUntil: "networkidle"});
    await page.waitForTimeout(300);
    assert.deepEqual(foreign, [], name);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name}: wider than the screen`);
    await check(page, await page.locator("#state").innerText(), await page.locator("#why").innerText());
    if (pictures) await page.screenshot({path: `${pictures}/${name}.png`, fullPage: !change});
    await page.close();
    console.log("ok", name);
  };
  const market = change => answer => { Object.assign(answer.market, change); return answer; };
  const never = async (page, state) => { assert.notEqual(state, "Open"); assert.equal(await page.locator("#state").getAttribute("data-state"), state === "Loading" ? "loading" : "unknown"); };

  await Promise.all([
    see("live", null, async page => { assert.equal(await page.locator(".card").count(), 6); assert.equal(await page.locator("#windows tr").count(), 4); assert.equal(await page.locator("#strip i").count(), 240); assert.equal(await page.locator("#venue-costs tr").count(), 3); }),
    see("phone", null, async page => assert.equal(await page.locator(".card").count(), 6), {width: 390, height: 844}),
    see("paused", market({state: "stale", error_code: 27, why: "the price is older than 30 seconds", price_age_seconds: 41}), async (page, state, why) => { assert.equal(state, "Paused"); assert.match(why, /refused now: the price is older/); }),
    see("unknown", market({state: "unknown", why: "the node did not answer"}), never),
    see("old", answer => ({...answer, as_of: now() - 600}), async (page, state, why) => { await never(page, state); assert.match(why, /no recent reading/); })]);
  await Promise.all([
    see("server-error", () => 500, never), see("too-many", () => 429, never), see("offline", () => null, never), see("not-json", () => "<html>", never), see("other-form", answer => ({...answer, schema: "x"}), never),
    see("changed-program", answer => { answer.deployment = {...answer.deployment, status: "changed", matches: {...answer.deployment.matches, elf_sha256: false}}; answer.alerts = [{level: "bad", text: "The deployed program is not the recorded one"}]; return answer; },
      async page => { assert.match(await page.locator("#match").innerText(), /^No\./); assert.equal(await page.locator("#alerts li").count(), 1); assert.equal(await page.locator('[data-ok="no"]').count(), 1); }),
    see("imperial-away", null, async page => { assert.equal(await page.locator("#venue-live").isVisible(), false); assert.match(await page.locator("#venue-state").innerText(), /Not available now: Imperial did not answer/); assert.equal(await page.locator("#state").getAttribute("data-state") === "loading", false); },
      undefined, venue => ({...venue, status: "unavailable", why: "Imperial did not answer", market: null, totals: null, our_price_differs_bps: null})),
    see("imperial-halted", null, async page => assert.match(await page.locator("#venue-state").innerText(), /halted/), undefined, venue => ({...venue, market: {...venue.market, halted: true}})),
    see("text-stays-text", answer => { answer.limits = ["<img src=x onerror=alert(1)>"]; answer.market.why = "<b>x</b>"; answer.market.state = "refused"; return answer; }, async page => { assert.equal(await page.locator("#limits img, #why b").count(), 0); }),
    see("keyboard", null, async page => {
      await page.keyboard.press("Tab"); assert.equal(await page.evaluate(() => document.activeElement.className), "skip");
      await page.locator("#strip").focus(); await page.keyboard.press("ArrowLeft"); await page.keyboard.press("ArrowLeft");
      assert.match(await page.locator("#hover").innerText(), /Open|Refused|Price too old|Could not tell|No reading/);
    })]);
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
