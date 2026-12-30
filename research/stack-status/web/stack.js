"use strict";
// Every value from the server goes into the page as text. Whole numbers come as strings and stay exact.
const $ = id => document.getElementById(id);
const EXPLORER = "https://explorer.solana.com/", NONE = "–";
const TITLE = {open: "Open", stale: "Paused", refused: "Refused", unknown: "Unknown", loading: "Loading"};
const NAME = {open: "Open", stale: "Price too old", refused: "Refused", unknown: "Could not tell", missing: "No reading"};
let status = null, recent = null, venue = null, away = null, drawn = null;

function make(tag, text, given = {}) {
  const node = document.createElement(tag);
  if (text !== null && text !== undefined) node.textContent = String(text);
  for (const [name, value] of Object.entries(given)) node.setAttribute(name, value);
  return node;
}
function units(whole, decimals, shown) {
  if (typeof whole !== "string" || !/^-?\d{1,40}$/.test(whole)) return NONE;
  const value = BigInt(whole), sign = value < 0n ? "-" : "", digits = String(value < 0n ? -value : value).padStart(decimals + 1, "0");
  return `${sign}${digits.slice(0, -decimals)}.${digits.slice(-decimals).slice(0, shown)}`;
}
const percent = value => typeof value === "number" ? `${value.toFixed(1)}%` : NONE;
const seconds = value => typeof value !== "number" ? NONE : value < 120 ? `${value} s` : value < 7200 ? `${Math.floor(value / 60)} min` : `${Math.floor(value / 3600)} h`;
const time = value => new Date(value * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"});
const count = value => typeof value === "string" && /^\d+$/.test(value) ? BigInt(value).toLocaleString("en-US") : typeof value === "number" ? value.toLocaleString("en-US") : NONE;
function link(text, url) {
  const node = make("a", text);
  if (typeof url === "string" && url.startsWith("https://")) node.href = url;
  return node;
}
const address = key => link(key, `${EXPLORER}address/${encodeURIComponent(key)}?cluster=devnet`);

function row(name, value, mark, ok) {
  const line = make("div"), cell = make("dd", value instanceof Node ? null : value);
  if (value instanceof Node) cell.append(value);
  line.append(make("dt", name), cell);
  if (mark) line.append(make("dd", mark, {class: "mark", "data-ok": ok}));
  return line;
}

// The market is only as fresh as the last reading. An old answer never keeps its state.
function head() {
  const now = Date.now() / 1000, late = status ? Math.max(0, Math.round(now - status.as_of)) : null;
  const old = !status || away || late > status.stale_after_seconds;
  const market = status && status.market, state = old ? (status || away ? "unknown" : "loading") : market.state;
  const title = $("state");
  if (title.dataset.state !== state) { title.dataset.state = state; title.textContent = TITLE[state] || "Unknown"; }
  const why = state === "loading" ? "Reading the market…" : old ? (status ? "There is no recent reading. The numbers below are old." : "The status service did not answer. It will be asked again.")
    : state === "open" ? "A trade would pass now." : state === "unknown" ? `This reading gave no answer: ${market.why}.` : `A trade would be refused now: ${market.why}.`;
  if ($("why").textContent !== why) $("why").textContent = why;
  $("main").classList.toggle("old", old);
  for (const id of ["price", "age"]) $(id).classList.toggle("off", old);
  if (!status) return;
  const value = units(market.price_in_force.value, market.price_in_force.decimals, 2);
  $("price").textContent = value === NONE ? NONE : `$${value}`;
  $("age").textContent = seconds(market.price_age_seconds);
  $("age-limit").textContent = `The program stops at ${market.price_age_limit_seconds} s`;
  $("read").textContent = `${seconds(late)} ago`;
  $("slot").textContent = market.context_slot ? `Slot ${count(market.context_slot)}` : "";
}

function windows() {
  const body = $("windows"), lines = [];
  for (const [name, one] of Object.entries(status.windows)) {
    const line = make("tr"), label = make("th", {"1h": "1 hour", "24h": "24 hours", "72h": "3 days", "7d": "7 days"}[name] || name, {scope: "row"});
    if (!one.full) label.append(make("span", `  so far ${seconds(one.to - one.from)}`, {class: "hover"}));
    line.append(label, ...[percent(one.open_share), one.stale, one.refused, one.unknown, percent(one.coverage), seconds(one.longest_not_open_seconds), seconds(one.price_age_seconds.p95)].map(text => make("td", text)));
    const cell = make("td"), to = make("a", "JSON", {href: `/api/stack/receipts/${encodeURIComponent(name)}`, "aria-label": `Receipt for ${name}`});
    cell.append(to); line.append(cell); lines.push(line);
  }
  body.replaceChildren(...lines);
}

function strip() {
  if (!recent || drawn === recent.as_of) return;
  drawn = recent.as_of;
  const every = recent.recent.every_seconds, found = new Map(recent.recent.rows.map(one => [one[0], one])), cells = [], tally = {};
  for (let tick = recent.recent.last_tick - 3600 + every; tick <= recent.recent.last_tick; tick += every) {
    const one = found.get(tick), state = one && NAME[one[1]] ? one[1] : "missing", cell = make("i", null, {"data-state": state});
    cell.dataset.text = `${time(tick)}  ${NAME[state]}${one && one[3] !== null ? `, price ${one[3]} s old` : ""}`;
    tally[state] = (tally[state] || 0) + 1; cells.push(cell);
  }
  const box = $("strip"), at = [...box.children].findIndex(cell => cell.classList.contains("on"));
  box.replaceChildren(...cells);
  if (at >= 0 && cells[at]) point(at);
  box.setAttribute("aria-label", `${cells.length} readings in the last hour: ${Object.entries(tally).map(([state, n]) => `${n} ${NAME[state].toLowerCase()}`).join(", ")}. Use the arrow keys to read them one by one.`);
}
function point(index) {
  const cells = [...$("strip").children];
  cells.forEach((cell, i) => cell.classList.toggle("on", i === index));
  $("hover").textContent = cells[index] ? cells[index].dataset.text : "";
}
const chosen = () => [...$("strip").children].findIndex(cell => cell.classList.contains("on"));
$("strip").addEventListener("pointermove", event => {
  const box = $("strip").getBoundingClientRect(), n = $("strip").children.length;
  if (n) point(Math.min(n - 1, Math.max(0, Math.floor((event.clientX - box.left) / box.width * n))));
});
$("strip").addEventListener("pointerleave", () => point(-1));
$("strip").addEventListener("blur", () => point(-1));
$("strip").addEventListener("keydown", event => {
  const n = $("strip").children.length, step = {ArrowLeft: -1, ArrowRight: 1}[event.key], at = chosen();
  if (!step || !n) return;
  event.preventDefault();
  point(Math.min(n - 1, Math.max(0, (at < 0 ? n : at) + step)));
  $("hover").setAttribute("role", "status");
});

function rights() {
  const found = status.market.rights, want = status.expected.market_authority;
  if (!found) return [row("Change the market\u2019s settings", address(want), "Not checked", "")];
  const holders = [...new Set(Object.values(found))];
  return holders.map(key => row(holders.length > 1 ? `Change the market: ${Object.keys(found).filter(name => found[name] === key).join(", ").replaceAll("_", " ")}` : "Change the market\u2019s settings", address(key), key === want ? "Matches" : "Differs", key === want ? "yes" : "no"));
}

function deployment() {
  const found = status.deployment, want = status.expected, same = found && found.matches || {}, known = found && found.status !== "unknown";
  $("match").textContent = !known ? `The deployment could not be checked${found && found.why ? `: ${found.why}` : ""}. The recorded values are below.`
    : found.status === "match" ? `Yes. The whole program was read back from Devnet at ${time(found.checked_at)} and has the recorded hash, owner and slot.` : "No. Something differs from the record. See the lines marked below.";
  const mark = name => known ? [same[name] ? "Matches" : "Differs", same[name] ? "yes" : "no"] : ["Not checked", ""];
  const seen = known ? found.seen : want;
  $("identity").replaceChildren(row("Program", address(status.market.addresses.program)), row("SHA-256 of the program", seen.elf_sha256, ...mark("elf_sha256")), row("Deployed in slot", count(seen.deployed_slot), ...mark("deployed_slot")),
    row("Network", `Devnet, ${seen.genesis}`, ...mark("genesis")), row("Market", address(status.market.addresses.market)), row("Price account, Chainlink", address(status.market.addresses.feed)));
  const keeper = status.operator, sol = units(keeper.lamports, 9, 3), last = keeper.last && keeper.last.last_success;
  $("roles").replaceChildren(row("Replace the program", seen.upgrade_authority ? address(seen.upgrade_authority) : "nobody", ...mark("upgrade_authority")),
    ...rights(), row("Refresh the price", address(keeper.wallet)), row("Its fee wallet", sol === NONE ? NONE : `${sol} Devnet SOL${last ? `, last refresh ${time(last)}` : ""}`), row("Nodes compared", {agree: "Two, and they agree", disagree: `They disagree: ${status.nodes.why}`, unknown: `Not now: ${status.nodes.why}`, not_run: "Not run. Only one node is set up"}[status.nodes.agreement] || NONE));
}

function alerts() {
  const box = $("alerts");
  box.replaceChildren(...status.alerts.map(one => make("li", one.text, {"data-level": one.level})));
  box.hidden = !status.alerts.length;
}

function components(answer) {
  $("components").replaceChildren(...answer.components.map(part => {
    const card = make("article", null, {class: "card"}), list = make("dl"), missing = make("ul"), links = make("div", null, {class: "links"});
    list.append(...part.shown.map(one => { const line = make("div"); line.append(make("dt", one.label), make("dd", one.value)); return line; }));
    missing.append(...part.missing.map(text => make("li", text)));
    links.append(...part.links.map(one => link(one.text, one.url)));
    card.append(make("span", part.gate, {class: "pill"}), make("h3", part.name), make("p", part.summary), make("p", `${part.evidence_text}. No outside review yet.`, {class: "who"}), list, make("h4", "Missing"), missing, links);
    return card;
  }));
}

async function get(path) {
  const answer = await fetch(path, {cache: "no-store", credentials: "omit", signal: AbortSignal.timeout(8000)});
  if (!answer.ok) throw new Error(`HTTP ${answer.status}`);
  const value = await answer.json();
  if (value.schema !== "crust/stack-status/v1" || !Number.isInteger(value.as_of)) throw new Error("another form");
  return value;
}
function perps() {
  const one = venue.venue, live = one.status === "live";
  $("venue-live").hidden = !live;
  $("venue-state").hidden = live && !one.market.halted;
  $("venue-state").textContent = live ? "Trading is halted at Imperial." : `Not available now: ${one.why}.`;
  if (!live) return;
  const market = one.market, rate = Number(market.funding_percent_per_hour), far = Number(one.our_price_differs_bps), dollars = value => value === null || value === undefined ? NONE : `$${value}`;
  $("venue-mid").textContent = dollars(market.mid);
  $("venue-far").textContent = one.our_price_differs_bps === null ? "" : `Our test price is ${Math.abs(far / 100).toFixed(2)}% ${far < 0 ? "lower" : "higher"}`;
  $("venue-spread").textContent = `${(Number(market.spread_bps) / 100).toFixed(4)}%`;
  $("venue-funding").textContent = `${Math.abs(rate).toFixed(4)}%`;
  $("venue-pays").textContent = rate === 0 ? "Nobody pays" : rate > 0 ? "Longs pay shorts" : "Shorts pay longs";
  $("venue-volume").textContent = one.totals ? `$${(Number(one.totals.volume_24h_usd) / 1e6).toFixed(1)}M` : NONE;
  $("venue-costs").replaceChildren(...market.open.map(size => {
    const line = make("tr"), cell = side => side ? [dollars(side.average_price), dollars(side.total_usd)] : [NONE, "More than the shown book"];
    line.append(make("th", `$${count(size.usd)}`, {scope: "row"}), ...[...cell(size.long), ...cell(size.short)].map(text => make("td", text)));
    return line;
  }));
}

let listed = false;
async function load() {
  try {
    const [one, two, three] = await Promise.all([get("/api/stack/status"), get("/api/stack/markets/sol-usd"), get("/api/stack/venues/imperial")]);
    status = one; recent = two; venue = three; away = null;
    for (const draw of [head, windows, strip, deployment, alerts, perps]) draw();
    $("limits").replaceChildren(...status.limits.map(text => make("li", text)));
    if (status.service.commit) $("commit").textContent = `· ${status.service.commit.slice(0, 10)}`;
    if (!listed) { components(await get("/api/stack/components")); listed = true; }
  } catch (error) { away = String(error); head(); }
  setTimeout(load, document.hidden ? 60000 : 10000);
}
setInterval(head, 1000);
load();
