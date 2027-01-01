"use strict";
// A read-only terminal. It reads two things: the status service (research/stack-status), and /terminal-data.json, which research/percolator-terminal/build.py
// writes from pinned receipts. It has no wallet, sends nothing, and every value goes in as text. A missing value stays missing.
const SERVICE = "https://crust-stack-status-production.up.railway.app/api/stack/", NONE = "–", LIMIT = 30, MILLION = 1000000n;
const $ = id => document.getElementById(id);
const say = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };
function el(tag, set = {}, ...inside) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(set)) if (v !== null && v !== undefined) k === "text" ? node.textContent = v : node.setAttribute(k, v);
  node.append(...inside.filter(x => x !== null));
  return node;
}
function drawn(tag, set, ...inside) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(set)) node.setAttribute(k, v);
  node.append(...inside);
  return node;
}
// -- whole numbers, never floats, for money
const whole = text => typeof text === "string" && /^\d{1,30}$/.test(text) ? BigInt(text) : null;
function money(value, digits = 2) {
  if (value === null) return NONE;
  const minus = value < 0n, cut = 10n ** BigInt(6 - digits), rest = (minus ? -value : value) / cut, unit = 10n ** BigInt(digits);
  return `${minus ? "−" : ""}$${(rest / unit).toLocaleString("en-US")}${digits ? "." + String(rest % unit).padStart(digits, "0") : ""}`;
}
const plain = value => { const minus = value < 0n, v = minus ? -value : value, part = String(v % MILLION).padStart(6, "0").replace(/0+$/, ""); return `${minus ? "−" : ""}${(v / MILLION).toLocaleString("en-US")}${part ? "." + part : ""}`; };
function typed(text) {
  const found = /^(\d{1,9})(?:[.,](\d{1,6}))?$/.exec(text.trim());
  return found ? BigInt(found[1]) * MILLION + BigInt((found[2] || "").padEnd(6, "0")) : null;
}
const clock = seconds => new Date(seconds * 1000).toISOString().slice(11, 19);
const short = hash => `${hash.slice(0, 8)}…${hash.slice(-6)}`;
const link = (href, text) => el("a", {href, text, rel: "noopener"});

// -- what the page knows
let status = null, history = null, venue = null, data = null, chosen = "crust", view = null, range = 60, table = false, at = null, step = 0, seen = [];
const fresh = one => one && Date.now() / 1000 - one.as_of <= one.stale_after_seconds;
const MARKETS = [
  {id: "crust", name: "SOL / USD", kind: "Crust, Devnet test", find: "sol usd crust percolator devnet test"},
  {id: "recorded", name: "SOL / USD prices", kind: "Mainnet accounts, recorded", find: "sol usd pyth chainlink mainnet price recorded"},
  {id: "imperial", name: "SOL-PERP", kind: "Imperial, for comparison", find: "sol perp imperial phoenix compare"},
  {id: "local", name: "SOL / USD story", kind: "Local run, made up", find: "sol usd local story simulated test"},
  {id: "btc", name: "BTC / USD", kind: "No Crust market", find: "btc bitcoin usd"},
  {id: "eth", name: "ETH / USD", kind: "No Crust market", find: "eth ether usd"},
];

// One line of facts for each market. Nothing is carried over from an old answer.
function facts(id) {
  const off = (state, text) => ({state, text, network: NONE, price: null, age: NONE, source: NONE, confidence: NONE, read: NONE});
  if (id === "crust") {
    if (!fresh(status)) return {...off("loading", status === null ? "Loading" : "Not available"), network: "Devnet"};
    const m = status.market, open = m.state === "open", source = m.source || {};
    return {state: open ? "open" : m.state === "unknown" ? "loading" : "stopped", text: {open: "Open", stale: "Paused, price too old", refused: "Refused"}[m.state] || "Unknown", network: "Devnet, test tokens",
      price: m.price_in_force ? whole(m.price_in_force.value) : null, usable: open, age: typeof m.price_age_seconds === "number" ? `${m.price_age_seconds} s of ${m.price_age_limit_seconds}` : NONE,
      source: source.name || NONE, confidence: source.confidence === null ? "none given" : source.confidence || NONE, read: `${clock(m.observed_at)} UTC`};
  }
  if (id === "imperial") {
    const one = fresh(venue) && venue.venue.status === "live" ? venue.venue : null;
    if (!one) return {...off("loading", venue === null ? "Loading" : "Not available"), network: "Mainnet, real money"};
    return {state: one.market.halted ? "stopped" : "open", text: one.market.halted ? "Halted" : "Trading there", network: "Mainnet, real money", price: typed(one.market.mid), age: NONE, source: "Imperial's public book", confidence: NONE, read: `${clock(one.observed_at)} UTC`};
  }
  if (id === "recorded") {
    const p = data && data.prices;
    if (!p) return off(data === null ? "loading" : "none", data === null ? "Loading" : "Not available");
    return {...off("recorded", "Recorded, not live"), network: "Mainnet, read only", source: p.sources.map(s => s.name).join(", "), confidence: "see the receipt", read: `${p.day}, ${clock(p.began)} UTC`};
  }
  if (id === "local") {
    if (!data) return off(data === null ? "loading" : "none", data === null ? "Loading" : "Not available");
    return {...off("local", "Local, made up"), network: "None, one process", price: whole(data.story.steps[step].price), source: "Made up", read: "Recorded run"};
  }
  return off("none", "Not supported");
}

// -- markets
function markets() {
  const words = $("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = MARKETS.filter(m => words.every(w => (m.name + " " + m.kind + " " + m.find).toLowerCase().includes(w)));
  $("list").replaceChildren(...shown.map(m => {
    const f = facts(m.id), row = el("div", {role: "option", id: `m-${m.id}`, "aria-selected": String(m.id === chosen)}, el("b", {}, m.name, el("span", {text: money(f.price)})), el("span", {class: "dot", "data-state": f.state, text: m.kind}));
    row.addEventListener("click", () => choose(m.id));
    return row;
  }));
  $("none").hidden = shown.length > 0;
  shown.some(m => m.id === chosen) ? $("list").setAttribute("aria-activedescendant", `m-${chosen}`) : $("list").removeAttribute("aria-activedescendant");
  return shown;
}
function choose(id) { chosen = id; view = null; at = null; draw(); }
function strip() {
  const f = facts(chosen), price = {imperial: "Middle of the book", local: "Price in this step"}[chosen] || "Price in force";
  $("s-state").dataset.state = f.state;
  say("s-state", f.text); say("s-network", f.network); say("s-price-name", price); say("s-price", money(f.price)); say("s-age", f.age); say("s-source", f.source); say("s-confidence", f.confidence); say("s-read", f.read);
}

// -- the chart: one axis, gaps where a reading is missing
function views() {
  if (chosen === "crust") return [["age", "Age of the price"], ["price", "Price since you opened"]];
  if (chosen === "recorded") return [["price", "Price"], ["age", "Age of the price"]];
  if (chosen === "local") return [["price", "Price in the story"]];
  return [];
}
// {lines: [{name, color, points: [[time, value or null, good]]}], limit, unit, every, note} or {empty: [title, why]}
function series() {
  const age = {unit: " s", digits: 0, limit: LIMIT, floor: 0};
  if (chosen === "crust" && view === "age") {
    if (!fresh(history)) return {empty: history === null ? ["Loading", ""] : ["Not available", "The status service has no recent reading, so there is nothing to draw."]};
    const rows = history.recent.rows, bad = rows.filter(r => r[1] !== "open").length;
    return {...age, every: history.recent.every_seconds, lines: [{name: "Age of the price", color: "#9945FF", points: rows.map(r => [r[0], r[3], r[1] === "open", r[1] === "open" ? "open" : `${r[1]}${r[2] === null ? "" : `, code ${r[2]}`}`])}],
      note: `Devnet, one reading every ${history.recent.every_seconds} seconds for the last hour. ${bad ? `${bad} of ${rows.length} readings found the market closed.` : "It was open at every reading."}`};
  }
  if (chosen === "crust") return seen.length > 1 ? {every: 20, digits: 2, unit: "", dollars: true, lines: [{name: "Price in force", color: "#9945FF", points: seen}], note: "Only what this page has read since you opened it. The service keeps no price history, and nothing is filled in."} :
    {empty: ["Not enough readings yet", "This line starts when you open the page. The service keeps no price history."]};
  if (chosen === "recorded") {
    const p = data && data.prices;
    if (!p) return {empty: data === null ? ["Loading", ""] : ["Not available", "There is no recording in this build."]};
    const column = view === "age" ? 2 : 1, times = p.rows.map(r => p.began + r[0] * p.every);
    const lines = p.sources.map((s, i) => ({name: s.name, color: ["#9945FF", "#e8703a"][i], points: p.rows.map((r, n) => { const got = r[1 + i]; return got ? [times[n], column === 1 ? Number(got[0]) / 1e8 : got[1], got[1] <= LIMIT, got[1] <= LIMIT ? "fresh" : `${got[1]} s old`] : [times[n], null, false, "missing"]; })}));
    const shares = p.sources.map(s => `${s.name} ${s.fresh} of ${p.rows.length}`).join(", ");
    return {...(view === "age" ? age : {digits: 2, unit: "", dollars: true}), every: p.every, lines, note: `Recorded on ${p.day}. Not live. Readings with a price of at most ${LIMIT} seconds: ${shares}. A dotted part is older than that.`};
  }
  if (chosen === "local") return data ? {digits: 2, unit: "", dollars: true, story: true, lines: [{name: "Made-up price", color: "#9945FF", points: data.story.steps.map((s, i) => [i, Number(s.price) / 1e6, true, s.what])}], note: "The made-up price at each step of the market story below."} : {empty: data === null ? ["Loading", ""] : ["Not available", ""]};
  if (chosen === "imperial") return {empty: ["No chart for this market", "Only the newest numbers are read from Imperial, and no history. They are in the table under Readings."]};
  return {empty: ["Not supported", "Crust has no market for this, so there is no price, no chart and no position to preview."]};
}
function windowed(s) {
  if (s.story || !s.lines) return s;
  const last = Math.max(...s.lines.flatMap(l => l.points.map(p => p[0])));
  return {...s, lines: s.lines.map(l => ({...l, points: l.points.filter(p => p[0] > last - range * 60)}))};
}
const shown = (s, v) => v === null ? "missing" : s.dollars ? `$${v.toFixed(2)}` : `${v.toFixed(s.digits)}${s.unit}`;
let geometry = null;
function chart() {
  const tabs = views();
  if (!tabs.some(t => t[0] === view)) view = tabs.length ? tabs[0][0] : null;
  say("h-chart", MARKETS.find(m => m.id === chosen).name);
  buttons("series", tabs, view, v => { view = v; at = null; draw(); }, "tab");
  const s = windowed(series()), ranged = !s.empty && !s.story;
  buttons("ranges", ranged ? [[15, "15 min"], [30, "30 min"], [60, "1 h"]] : [], range, v => { range = v; at = null; draw(); }, "button");
  $("as-table").hidden = Boolean(s.empty);
  $("as-table").setAttribute("aria-pressed", String(table));
  say("note", s.note || "");
  geometry = null;
  if (s.empty) {
    $("legend").replaceChildren(); $("table").hidden = true; $("plot").hidden = false; say("reading", "");
    $("plot").setAttribute("aria-label", s.empty.join(". "));
    return $("plot").replaceChildren(el("div", {class: "empty"}, el("img", {src: "/brand/crust-lobster.svg", alt: "", width: 60, height: 64}), el("b", {text: s.empty[0]}), el("span", {text: s.empty[1]})));
  }
  const mark = (color, text, thin) => { const i = el("i", thin ? {class: "thin"} : {}); i.style.setProperty("--c", color); return el("span", {}, i, text); };
  $("legend").replaceChildren(...(s.lines.length > 1 ? s.lines.map(l => mark(l.color, l.name)) : []), ...(s.limit ? [mark("#fbbf24", `Limit, ${s.limit} s`, true)] : []));
  $("plot").hidden = table; $("table").hidden = !table;
  table ? asTable(s) : plot(s);
  point();
}
function asTable(s) {
  const head = el("tr", {}, el("th", {text: s.story ? "Step" : "Time, UTC"}), ...s.lines.flatMap(l => [el("th", {class: "n", text: l.name}), el("th", {text: "State"})]));
  const rows = s.lines[0].points.map((p, i) => el("tr", {}, el("td", {text: s.story ? String(p[0] + 1) : clock(p[0])}), ...s.lines.flatMap(l => [el("td", {class: "n", text: shown(s, l.points[i][1])}), el("td", {text: l.points[i][3]})])));
  $("table").replaceChildren(el("table", {}, el("thead", {}, head), el("tbody", {}, ...rows.reverse())));
}
function plot(s) {
  const box = $("plot"), W = Math.max(box.clientWidth, 260), H = Math.max(box.clientHeight, 200), left = 52, right = 12, top = 12, bottom = 24;
  const all = s.lines.flatMap(l => l.points), values = all.map(p => p[1]).filter(v => v !== null).concat(s.limit ? [s.limit] : []);
  if (!values.length) return box.replaceChildren(el("div", {class: "empty"}, el("b", {text: "Nothing was read in this time"})));
  let low = s.floor ?? Math.min(...values), high = Math.max(...values);
  const pad = Math.max((high - low) * .12, s.dollars ? .02 : 1);
  if (s.floor === undefined) low -= pad;
  high += pad;
  const t0 = all[0][0], t1 = Math.max(...all.map(p => p[0])), x = t => left + (t1 === t0 ? .5 : (t - t0) / (t1 - t0)) * (W - left - right), y = v => top + (high - v) / (high - low) * (H - top - bottom);
  const svg = drawn("svg", {viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true"});
  const apart = (s.dollars ? [.01, .02, .05, .1, .2, .5, 1, 2, 5, 10, 20, 50] : [1, 2, 5, 10, 20, 60, 120, 300, 600]).find(a => (high - low) / a <= 6) || high - low;
  for (let n = Math.ceil(low / apart - 1e-9); n * apart <= high; n++) {
    const v = n * apart;
    svg.append(drawn("line", {x1: left, x2: W - right, y1: y(v), y2: y(v), stroke: "#1c1c20"}), drawn("text", {x: left - 8, y: y(v) + 4, "text-anchor": "end"}, s.dollars ? v.toFixed(2) : `${Math.round(v)} s`));
  }
  const marks = s.story ? all.map(p => p[0]) : Array.from({length: W < 420 ? 3 : 5}, (_, i, n = W < 420 ? 2 : 4) => t0 + (t1 - t0) * i / n);
  marks.forEach((t, i) => svg.append(drawn("text", {x: x(t), y: H - 6, "text-anchor": i === 0 ? "start" : i === marks.length - 1 ? "end" : "middle"}, s.story ? String(t + 1) : clock(t).slice(0, 5))));
  if (s.limit) svg.append(drawn("line", {x1: left, x2: W - right, y1: y(s.limit), y2: y(s.limit), stroke: "#fbbf24", "stroke-width": 1.5, "stroke-dasharray": "2 4"}));
  for (const line of s.lines) {
    // A piece goes from one reading to the next. A reading that is missing, or too far away, ends it.
    const good = [], old = [];
    line.points.forEach((p, i) => {
      const before = line.points[i - 1];
      if (!before || p[1] === null || before[1] === null || (s.every && p[0] - before[0] > s.every * 1.6)) return;
      (s.limit || (p[2] && before[2]) ? good : old).push(`M${x(before[0]).toFixed(1)} ${y(before[1]).toFixed(1)}L${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`);
    });
    svg.append(drawn("path", {d: good.join(""), fill: "none", stroke: line.color, "stroke-width": 2, "stroke-linecap": "round", class: "line"}), drawn("path", {d: old.join(""), fill: "none", stroke: line.color, "stroke-width": 1.5, "stroke-dasharray": "1 4", "stroke-linecap": "round", class: "old"}));
    if (chosen === "crust" && view === "age") line.points.filter(p => !p[2] && p[1] !== null).forEach(p => svg.append(drawn("circle", {cx: x(p[0]), cy: y(p[1]), r: 4.5, fill: "#fbbf24", stroke: "#000", "stroke-width": 2, class: "closed"})));
    if (s.story) line.points.forEach(p => svg.append(drawn("circle", {cx: x(p[0]), cy: y(p[1]), r: p[0] === step ? 6 : 4, fill: p[0] === step ? "#fafafa" : line.color, stroke: "#000", "stroke-width": 2})));
  }
  const cross = drawn("line", {y1: top, y2: H - bottom, stroke: "#71717a", visibility: "hidden"});
  svg.append(cross);
  box.replaceChildren(svg);
  box.setAttribute("aria-label", `${s.lines.map(l => l.name).join(" and ")}, ${s.story ? `${all.length} steps` : `${clock(t0)} to ${clock(t1)} UTC`}. Left and right arrows read single values.`);
  geometry = {s, x, cross, points: s.lines[0].points};
}
function point() {
  if (!geometry) return say("reading", "");
  const {s, x, cross, points} = geometry;
  if (at === null || !points[at]) { cross.setAttribute("visibility", "hidden"); return say("reading", ""); }
  const t = points[at][0];
  cross.setAttribute("x1", x(t)); cross.setAttribute("x2", x(t)); cross.setAttribute("visibility", "visible");
  say("reading", `${s.story ? `Step ${t + 1}` : clock(t) + " UTC"}  ${s.lines.map(l => `${s.lines.length > 1 ? l.name + " " : ""}${shown(s, l.points[at][1])}${l.points[at][3] ? `, ${l.points[at][3]}` : ""}`).join("   ")}`);
}
function buttons(id, rows, now, pick, kind) {
  const box = $(id), key = rows.map(r => r.join()).join();
  if (box.dataset.key !== key) {
    box.dataset.key = key;
    box.replaceChildren(...rows.map(([value, text]) => { const b = el("button", {type: "button", text, "data-value": value, role: kind === "tab" ? "tab" : null}); b.addEventListener("click", () => pick(value)); return b; }));
  }
  box.hidden = rows.length === 0;
  for (const b of box.children) { const on = b.dataset.value === String(now); b.setAttribute(kind === "tab" ? "aria-selected" : "aria-pressed", String(on)); if (kind === "tab") b.tabIndex = on ? 0 : -1; }
}

// -- a position, only worked out
function position() {
  const f = facts("crust"), price = f.usable && chosen === "crust" ? f.price : null, size = typed($("size").value), have = typed($("money").value), out = $("o-say");
  const end = (state, text) => { out.dataset.state = state; say("o-say", text); };
  say("o-price", money(price)); say("o-fee", chosen === "crust" ? "none" : NONE); say("o-value", NONE); say("o-left", NONE);
  if (chosen !== "crust") return end("no", "Only the Devnet test market can be previewed. Choose it in the list.");
  if (price === null) return end("no", "There is no price that is fresh enough, so the market would refuse.");
  if (size === null || size === 0n || have === null) return end("no", "Write the size and the money as numbers, with up to six digits after the point.");
  const value = (size * price + MILLION - 1n) / MILLION;                       // rounded up, like the program
  say("o-value", money((value + 9999n) / 10000n * 10000n)); say("o-left", money(have - value));
  const buy = document.querySelector("input[name=side]:checked").value === "1";
  end(have >= value ? "yes" : "no", have >= value ? `It would fit. You would ${buy ? "gain when SOL rises and lose when it falls" : "gain when SOL falls and lose when it rises"}.` : `It would be refused. ${money(value - have)} more test dollars are needed.`);
}

// -- Crust402, only in this page
const PERMISSION = {service: 7n, asset: 9n, most: 600n, expires: 1000n}, PRICES = [250n, 250n, 300n, 900n, 400n];
const wallet = Crust402.start(5000n, 0n, 1000n);
let quoteAt = 0, transfer = 0n;
const quote = () => ({id: BigInt(quoteAt + 1), service: 7n, asset: 9n, amount: PRICES[quoteAt % PRICES.length], resource: BigInt(42 + quoteAt), expires: 1000n});
function payment(reason, text) { $("q-say").dataset.state = reason ? "no" : "yes"; say("q-say", reason ? `Refused: ${Crust402.REASONS[reason]}.` : text); wallets(); }
function wallets() {
  const q = quote();
  say("q-thing", `number ${q.resource}`); say("q-price", `${q.amount} test units`); say("q-most", String(PERMISSION.most)); say("q-left", String(wallet.remaining)); say("q-payer", String(wallet.source));
  $("q-receipts").replaceChildren(...(wallet.receipts.length ? wallet.receipts.map(r => el("li", {text: `Quote ${r.quote.id}, report ${r.quote.resource}, ${r.paid} test units, ${wallet.delivered.some(d => d.id === r.quote.id) ? "handed over" : "not handed over yet"}`})) : [el("li", {text: "None yet."})]));
}
$("b-pay").addEventListener("click", () => {
  const text = $("pay").value.trim();
  if (!/^\d{1,19}$/.test(text)) { $("q-say").dataset.state = "no"; return say("q-say", "Write a whole number."); }
  transfer += 1n;
  const reason = Crust402.pay(PERMISSION, wallet, {quote: quote(), payTo: 7n, asset: 9n, paid: BigInt(text), transfer, now: BigInt(wallet.receipts.length + 1), agreed: true});
  payment(reason, "Simulated. A receipt was made for exactly this quote.");
});
$("b-deliver").addEventListener("click", () => payment(Crust402.deliver(wallet, quote()), "Simulated. The report was handed over, because this quote was paid."));
$("b-next").addEventListener("click", () => { quoteAt += 1; $("pay").value = String(quote().amount); $("q-say").dataset.state = "yes"; say("q-say", "The service sent a new quote."); wallets(); });

// -- the lower panel
function row(...cells) { return el("tr", {}, ...cells.map((c, i) => c instanceof Node ? el("td", {}, c) : el("td", i ? {class: "n", text: c} : {text: c}))); }
function grid(caption, head, rows) { return el("div", {class: "scroll"}, el("table", {}, caption ? el("caption", {text: caption}) : null, el("thead", {}, el("tr", {}, ...head.map((h, i) => el("th", {class: i ? "n" : null, text: h, scope: "col"})))), el("tbody", {}, ...rows))); }
const pairs = rows => el("dl", {class: "rows"}, ...rows.map(([k, v]) => el("div", {}, el("dt", {text: k}), v instanceof Node ? el("dd", {class: "hash"}, v) : el("dd", {class: "hash", text: v}))));
const nothing = () => el("p", {class: "fine", text: data === null ? "Loading." : "Not available. The recorded file could not be read."});
function story() {
  const box = $("p-story");
  if (!data) return box.replaceChildren(nothing());
  if (!box.dataset.made) {
    box.dataset.made = "1";
    const go = by => { step = Math.min(data.story.steps.length - 1, Math.max(0, step + by)); draw(); };
    const back = el("button", {type: "button", id: "back", text: "Back"}), next = el("button", {type: "button", id: "next", text: "Next step"});
    back.addEventListener("click", () => go(-1)); next.addEventListener("click", () => go(1));
    box.replaceChildren(el("p", {class: "sim", text: `A local run with made-up prices and test dollars, in the exact program file ${short(data.story.program.sha256)}.`}),
      el("div", {class: "step buttons"}, back, next, el("span", {id: "step-n"})), el("div", {role: "status"}, el("b", {id: "step-what"}), el("p", {class: "fine", id: "step-why"})), el("div", {id: "step-table"}));
  }
  const s = data.story.steps[step], of = (who, key) => [BigInt(s.traders[who][key]), BigInt(s.book[who][key])], rows = [];
  data.story.traders.forEach((name, who) => [["money", "capital", v => money(v)], ["gain, not money yet", "gain", v => money(v)], ["position, SOL", "position", plain]].forEach(([text, key, form]) => {
    const [program, book] = of(who, key);
    rows.push(row(`${name}, ${text}`, form(program), form(book), program === book ? "same" : "DIFFERENT"));
  }));
  $("back").disabled = step === 0; $("next").disabled = step === data.story.steps.length - 1;
  say("step-n", `${step + 1} of ${data.story.steps.length}`); say("step-what", s.what); say("step-why", s.why);
  $("step-table").replaceChildren(grid(`Price ${money(BigInt(s.price))}, in the vault ${money(BigInt(s.vault))}, of that fees ${money(BigInt(s.fees))}`, ["", "Program", "Separate book", ""], rows));
}
function proofs() {
  const box = $("p-proof");
  if (!data) return box.replaceChildren(nothing());
  if (box.dataset.made) return;
  box.dataset.made = "1";
  box.replaceChildren(el("p", {class: "fine", text: "A receipt says what was run, on which exact file. It is not an audit, and nobody else has repeated these yet."}), ...data.evidence.map(e => el("details", {id: `e-${e.id}`}, el("summary", {}, el("b", {text: e.title}), el("span", {text: e.status})),
    pairs([...e.counts, ["Covers", e.covers], ["Not covered", e.missing], ...e.artifacts.map(a => [`${a.name}, ${a.bytes.toLocaleString("en-US")} bytes`, a.sha256]), ["Receipt", link(e.receipt, short(e.receipt_sha256))], ...(e.pull ? [["Draft", link(e.pull, `Crust#${e.pull.split("/").pop()}`)]] : [])]))));
}
function readings() {
  const box = $("p-activity"), live = fresh(history), parts = [];
  if (chosen === "imperial") {
    const one = fresh(venue) && venue.venue.status === "live" ? venue.venue : null;
    if (!one) return box.replaceChildren(el("p", {class: "fine", text: venue === null ? "Loading." : "No recent answer from Imperial."}));
    const m = one.market, cost = o => o ? `$${o.total_usd}` : "more than the shown book";
    return box.replaceChildren(el("p", {class: "fine", text: "Imperial is a venue with real money. We are not affiliated, and our market does not use its price. The costs are our own sum over its public book, and not an offer."}),
      pairs([["Middle", `$${m.mid}`], ["Mark", `$${m.mark}`], ["Index", `$${m.index}`], ["Funding per hour", `${m.funding_percent_per_hour}%`], ["Read", `${clock(one.observed_at)} UTC`]]), grid("Cost to open", ["Size", "Buy", "Sell"], m.open.map(o => row(`$${Number(o.usd).toLocaleString("en-US")}`, cost(o.long), cost(o.short)))));
  }
  if (!live) return box.replaceChildren(el("p", {class: "fine", text: history === null ? "Loading." : "Not available. The status service has no recent reading."}));
  const rows = history.recent.rows, closed = rows.filter(r => r[1] !== "open").reverse(), text = r => r[1] === "open" ? "Open" : `${r[1][0].toUpperCase()}${r[1].slice(1)}${r[2] === null ? "" : `, code ${r[2]}`}`, line = r => row(clock(r[0]), text(r), r[3] === null ? "missing" : `${r[3]} s`);
  parts.push(grid(`Newest readings of the Devnet market. Each is one look from outside, not a trade.`, ["Time, UTC", "Market", "Age of the price"], rows.slice(-10).reverse().map(line)));
  parts.push(closed.length ? grid("Every reading of the last hour that was not open", ["Time, UTC", "Market", "Age of the price"], closed.map(line)) : el("p", {class: "fine", text: "Every reading of the last hour found the market open."}));
  box.replaceChildren(...parts);
}
function operator() {
  const box = $("p-operator");
  if (!fresh(status)) return box.replaceChildren(el("p", {class: "fine", text: status === null ? "Loading." : "Not available. The status service has no recent reading."}));
  const sol = (text, digits = 4) => { const v = whole(text); return v === null ? "missing" : `${(Number(v) / 1e9).toFixed(digits)} SOL`; }, windows = Object.entries(status.windows), day = status.windows["24h"], own = status.operator || {};
  const has = whole(own.lamports), spent = day && day.full ? whole(day.operator_fees_lamports) : null, load = data && data.settling;
  box.replaceChildren(grid("Measured on Devnet, with test SOL", ["Last", "Open", "Readings", "Missing", "Price age, half / 95%", "Fees"], windows.map(([name, w]) => row(name + (w.full ? "" : ", so far"), typeof w.open_share === "number" ? `${w.open_share.toFixed(2)}%` : "missing", `${w.sampled} of ${w.scheduled}`, String(w.missing), w.price_age_seconds ? `${w.price_age_seconds.p50} / ${w.price_age_seconds.p95} s` : "missing", sol(w.operator_fees_lamports)))),
    el("h3", {text: "The keeper's wallet"}), pairs([["Measured: has", sol(own.lamports)], ["Estimate: lasts at yesterday's pace", has !== null && spent ? `about ${(Number(has) / Number(spent)).toFixed(1)} days` : "unknown"], ["May", own.may || NONE], ["May not", own.may_not || NONE]]),
    ...(load ? [el("h3", {text: "Settling traders after a new price"}), pairs([["Measured locally: one in a transaction", `${load.one.toLocaleString("en-US")} lamports each`], [`Measured locally: ${load.most} in a transaction`, `${load.most_each} lamports each`], ["Receipt", link(load.receipt, short(load.receipt_sha256))]]), pairs([[`Measured locally: ${data.together.traders} traders, one in a transaction`, `${data.together.before.toLocaleString("en-US")} lamports`],
      [`The same ${data.together.traders}, twelve in a transaction`, `${data.together.after.toLocaleString("en-US")} lamports`], ["All accounts afterwards", data.together.same ? "the same bytes" : "DIFFERENT"], ["Receipt", link(data.together.receipt, short(data.together.receipt_sha256))]]),
      el("p", {class: "fine", text: "Our Devnet keeper settles no traders. These are local measurements, and only the base fee."})] : []),
    el("p", {class: "fine", text: "Read only. Nothing on this page starts, pays or changes the keeper."}));
}
function settling() {
  const box = $("p-settle");
  if (!data || !data.settlement) return box.replaceChildren(nothing());
  if (box.dataset.made) return;
  box.dataset.made = "1";
  box.replaceChildren(el("p", {class: "fine", text: "Crust402 lets an agent pay for one service within a permission. It is a model and a test, and it has never moved money."}),
    grid("", ["What", "State"], data.settlement.rows.map(g => el("tr", {}, el("td", {}, el("b", {text: g.what}), el("div", {class: "fine", text: g.why})), el("td", {class: "n", text: g.state})))),
    pairs([["Receipt", link(data.settlement.receipt, short(data.settlement.receipt_sha256))], ["Draft", link("https://github.com/Solizardking/Crust/pull/1443", "Crust#1443")]]));
}
function gates() { if (data && !$("gates").childElementCount) $("gates").append(grid("", ["What", "State"], data.gates.map(g => el("tr", {}, el("td", {}, el("b", {text: g.what}), el("div", {class: "fine", text: g.why})), el("td", {class: "n", text: g.state}))))); }

function draw() { markets(); strip(); chart(); position(); story(); proofs(); readings(); operator(); settling(); gates(); }

// -- keys: / goes to the search, arrows move in lists, tabs and the chart
function tabs(id) {
  const all = [...$(id).children], open = tab => all.forEach(t => { const on = t === tab; t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1; $(t.getAttribute("aria-controls")).hidden = !on; });
  all.forEach(t => t.addEventListener("click", () => open(t)));
  open(all[0]);
  return open;
}
const openSide = tabs("side-tabs"), openBottom = tabs("bottom-tabs");
document.addEventListener("keydown", e => {
  if (e.key === "/" && !e.ctrlKey && !e.metaKey && !/^(INPUT|TEXTAREA)$/.test(e.target.tagName)) { e.preventDefault(); $("search").focus(); return; }
  const way = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1}[e.key], tab = e.target.closest && e.target.closest("[role=tab]");
  if (tab && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
    const all = [...tab.parentElement.children], next = all[(all.indexOf(tab) + way + all.length) % all.length], box = tab.parentElement.id, n = all.indexOf(next);
    e.preventDefault(); next.click(); $(box).children[n].focus();
  } else if (e.target === $("list") || e.target === $("search")) {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && !(e.key === "Enter" && e.target === $("search")) && e.key !== "Escape") return;
    e.preventDefault();
    if (e.key === "Escape") { $("search").value = ""; return markets(); }
    const shownNow = markets(), i = shownNow.findIndex(m => m.id === chosen);
    if (shownNow.length) choose(shownNow[e.key === "Enter" && i >= 0 ? i : i < 0 ? 0 : (i + (way || 0) + shownNow.length) % shownNow.length].id);
    $("list").focus();
  } else if (e.target === $("plot") && geometry && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
    const end = geometry.points.length - 1;
    e.preventDefault(); at = at === null ? end : Math.min(end, Math.max(0, at + way)); point();
  }
});
$("search").addEventListener("input", markets);
["size", "money"].forEach(id => $(id).addEventListener("input", position));
document.querySelectorAll("input[name=side]").forEach(i => i.addEventListener("change", position));
$("as-table").addEventListener("click", () => { table = !table; chart(); });
$("plot").addEventListener("pointermove", e => {
  if (!geometry) return;
  const px = e.clientX - $("plot").getBoundingClientRect().left;
  at = geometry.points.reduce((best, p, i) => Math.abs(geometry.x(p[0]) - px) < Math.abs(geometry.x(geometry.points[best][0]) - px) ? i : best, 0);
  point();
});
$("plot").addEventListener("pointerleave", () => { at = null; point(); });
let width = 0;
new ResizeObserver(() => { const w = $("plot").clientWidth; if (w && w !== width) { width = w; chart(); } }).observe($("plot"));

// -- reading
async function get(url, schema) {
  const answer = await fetch(url, {cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(8000)});
  if (!answer.ok) throw new Error("HTTP");
  const value = await answer.json();
  if (value.schema !== schema) throw new Error("form");
  return value;
}
async function load() {
  const live = path => get(SERVICE + path, "crust/stack-status/v1").then(v => Number.isInteger(v.as_of) ? v : false, () => null);
  const [a, b, c] = await Promise.all([live("status"), live("markets/sol-usd"), live("venues/imperial")]);
  status = a || status || false; history = b || history || false; venue = c || venue || false;            // an old answer is kept, but fresh() stops it after a minute
  const m = a && a.market, p = m && m.price_in_force && whole(m.price_in_force.value);
  if (p !== null && p && (!seen.length || seen.at(-1)[0] !== m.observed_at)) seen = [...seen, [m.observed_at, Number(p) / 1e6, m.state === "open", m.state]].slice(-400);
  draw();
  setTimeout(load, document.hidden ? 60000 : 15000);
}
get("/terminal-data.json", "crust/terminal-data/v1").then(v => { data = v; }, () => { data = false; }).then(draw);
setInterval(draw, 5000);
wallets(); draw(); load();
