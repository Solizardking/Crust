"use strict";
// Shows the answers of the read-only status service (research/stack-status). No wallet, and every value goes in as text.
const SERVICE = "https://crust-stack-status-production.up.railway.app/api/stack/", NONE = "–";
const $ = id => document.getElementById(id);
const say = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };
const show = (id, state, text, why) => { $(id).dataset.state = state; say(id, text); say(id === "state" ? "why" : "venue-why", why); };
let status = null, venue = null;

function cents(whole) {
  if (typeof whole !== "string" || !/^\d{1,30}$/.test(whole)) return NONE;
  const digits = whole.padStart(7, "0");
  return `$${digits.slice(0, -6)}.${digits.slice(-6, -4)}`;
}
function clear(...ids) { ids.forEach(id => say(id, NONE)); }

// An answer older than a minute shows no state and no numbers.
function draw() {
  const now = Date.now() / 1000, fresh = one => one && now - one.as_of <= one.stale_after_seconds;
  if (!fresh(status)) {
    show("state", "loading", status === null ? "Loading" : "Unknown", status === null ? "" : "The status service has no recent reading.");
    clear("price", "age", "open", "program");
  } else {
    const market = status.market, day = status.windows["24h"], open = market.state === "open";
    show("state", open ? "open" : market.state === "unknown" ? "loading" : "stopped", {open: "Open", stale: "Paused", refused: "Refused"}[market.state] || "Unknown", open ? "A trade would pass now." : `Because ${market.why}.`);
    say("price", cents(market.price_in_force.value));
    say("age", typeof market.price_age_seconds === "number" ? `${market.price_age_seconds} s` : NONE);
    say("open", typeof day.open_share === "number" ? `${day.open_share.toFixed(1)}%${day.full ? "" : " so far"}` : NONE);
    say("program", {match: "Same as tested", changed: "Differs"}[status.deployment && status.deployment.status] || "Not checked");
  }
  const one = fresh(venue) ? venue.venue : null;
  if (!one || one.status !== "live") {
    show("venue", "loading", venue === null ? "Loading" : "Not available", venue === null ? "" : "No recent answer from Imperial.");
    return clear("mid", "funding", "small", "large");
  }
  const market = one.market, rate = Number(market.funding_percent_per_hour), cost = i => market.open[i].long ? `$${market.open[i].long.total_usd}` : "More than the shown book";
  show("venue", market.halted ? "stopped" : "open", market.halted ? "Halted" : "Trading", market.halted ? "Imperial has stopped this market." : "");
  say("mid", `$${Number(market.mid).toFixed(2)}`);
  say("funding", `${Math.abs(rate).toFixed(4)}%${rate ? rate > 0 ? ", longs pay" : ", shorts pay" : ""}`);
  say("small", cost(0));
  say("large", cost(2));
}
async function get(path) {
  const answer = await fetch(SERVICE + path, {cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(8000)});
  if (!answer.ok) throw new Error("HTTP");
  const value = await answer.json();
  if (value.schema !== "crust/stack-status/v1" || !Number.isInteger(value.as_of)) throw new Error("form");
  return value;
}
async function load() {
  await Promise.all([get("status").then(value => { status = value; }, () => { status = status || false; }), get("venues/imperial").then(value => { venue = value; }, () => { venue = venue || false; })]);
  draw();
  setTimeout(load, document.hidden ? 60000 : 15000);
}
setInterval(draw, 5000);
load();
