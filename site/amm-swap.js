import * as chain from "/amm-chain.js";

const NODE = "https://api.devnet.solana.com", DEVNET = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", FULL = 1_000_000_000n, NONE = "–";
const $ = id => document.getElementById(id);
const REASON = {101: "An account is not the pool's own.", 102: "The amount is too small or too large for this pool.", 103: "The price moved further than you accept. Try again, or accept more.", 105: "You already have 1,000 of this test token.", 1: "Your wallet does not have enough tokens."};
let pool = null, now = null, wallet = null, account = null, mine = null, has = null, mode = "swap", xToY = true, busy = false, broken = null, identity = 0, unsubscribe = null;

const wallets = new Map();
const usable = one => one && one.features && one.features["standard:connect"] && one.features["solana:signTransaction"] && (one.chains || []).includes("solana:devnet");
const register = (...found) => { found.filter(usable).forEach(one => wallets.set(one.name, one)); return () => {}; };
addEventListener("wallet-standard:register-wallet", event => { if (typeof event.detail === "function") event.detail({register}); });
dispatchEvent(new CustomEvent("wallet-standard:app-ready", {detail: {register}}));

async function rpc(method, ...params) {
  let answer;
  try {
    const reply = await fetch(NODE, {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify({jsonrpc: "2.0", id: 1, method, params}), credentials: "omit", signal: AbortSignal.timeout(15000)});
    if (reply.status === 429) throw new Error("Devnet's public node is busy. Wait a moment.");
    answer = await reply.json();
  } catch (error) { throw new Error(/busy/.test(error.message) ? error.message : "Devnet's public node did not answer."); }
  if (answer.error) throw Object.assign(new Error(words(answer.error.data && answer.error.data.err) || "Devnet refused this."), {refused: true});
  return answer.result;
}
function words(error) {
  if (!error) return "";
  const custom = error.InstructionError && error.InstructionError[1] && error.InstructionError[1].Custom;
  if (REASON[custom]) return REASON[custom];
  if (JSON.stringify(error).includes("BlockhashNotFound")) return "It took too long. Try again.";
  return error === "AccountNotFound" || JSON.stringify(error).includes("InsufficientFunds") ? "This wallet needs a little Devnet SOL for fees." : "Devnet refused this trade.";
}
const bytes = text => Uint8Array.from(atob(text), letter => letter.charCodeAt(0));
const text64 = data => btoa(Array.from(data, byte => String.fromCharCode(byte)).join(""));
function amountIn(value, mint, owner) {
  if (!value) return 0n;
  const data = bytes(value.data[0]);
  if (value.owner !== chain.TOKEN || data.length !== 165 || data[108] !== 1
      || chain.encode(data.subarray(0, 32)) !== mint || chain.encode(data.subarray(32, 64)) !== owner)
    throw new Error("A wallet token account is not initialized for this mint and owner.");
  return chain.readLittle(data, 64, 8);
}
function readMint(value, authority, noFreeze = true) {
  if (!value || value.owner !== chain.TOKEN) throw new Error("Invalid mint owner.");
  const data = bytes(value.data[0]);
  if (data.length !== 82 || data[44] !== 6 || data[45] !== 1
      || chain.readLittle(data, 0, 4) !== 1n || chain.encode(data.subarray(4, 36)) !== authority
      || (noFreeze && chain.readLittle(data, 46, 4) !== 0n)) throw new Error("Invalid test-token mint configuration.");
  return chain.readLittle(data, 36, 8);
}
async function verifyPoolConfig(config) {
  const [x, y] = [config.x, config.y].map(one => {
    if (one.decimals !== 6 || !["tSOL", "tUSD"].includes(one.symbol)) throw new Error("Unexpected token.");
    return chain.decode(one.mint);
  });
  const order = x.findIndex((v, i) => v !== y[i]);
  if (order < 0 || x[order] >= y[order] || config.x.symbol === config.y.symbol) throw new Error("Wrong mint order.");
  const enc = text => new TextEncoder().encode(text);
  const expected = await chain.programAddress([enc("pool"), x, y], config.program);
  const poolBytes = chain.decode(expected);
  const checks = await Promise.all([
    chain.programAddress([enc("vault"), poolBytes, x], config.program),
    chain.programAddress([enc("vault"), poolBytes, y], config.program),
    chain.programAddress([enc("shares"), poolBytes], config.program),
    chain.programAddress([enc("test")], config.program)]);
  if (expected !== config.pool || !checks.every((v,i) => v === [config.vault_x, config.vault_y, config.shares, config.test_authority][i]))
    throw new Error("Pool addresses do not match their program derivation.");
}

async function refresh() {
  const keys = [pool.pool, pool.shares, pool.vault_x, pool.vault_y, pool.x.mint, pool.y.mint, ...(account ? [mine.x, mine.y, mine.shares, account.address] : [])], who = account, revision = identity;
  const {value} = await rpc("getMultipleAccounts", keys, {encoding: "base64", commitment: "confirmed"});
  if (who !== account || revision !== identity) return;
  if (!value[0] || value[0].owner !== pool.program || !value[1] || !value[2] || !value[3]) throw new Error("The pool is not where it should be.");
  const found = {...chain.readPool(bytes(value[0].data[0]), pool), supply: readMint(value[1], pool.pool), at: Date.now()};
  readMint(value[4], pool.test_authority);
  readMint(value[5], pool.test_authority);
  if (amountIn(value[2], pool.x.mint, pool.pool) < found.x || amountIn(value[3], pool.y.mint, pool.pool) < found.y)
    throw new Error("Pool vault balances are below recorded reserves.");
  const balances = account ? {x: amountIn(value[6], pool.x.mint, account.address), y: amountIn(value[7], pool.y.mint, account.address), shares: amountIn(value[8], pool.shares, account.address), open: {x: !!value[6], y: !!value[7], shares: !!value[8]}, lamports: value[9] ? BigInt(value[9].lamports) : 0n} : null;
  now = found;
  has = balances;
}

const side = first => pool[xToY === first ? "x" : "y"], letter = first => xToY === first ? "x" : "y";
const low = value => value * (10_000n - BigInt($("slip").value)) / 10_000n;
function plan() {
  const typed = chain.parse($("first").value, 6);
  if (!now || typed === null || typed === 0n) return {problem: "Enter an amount"};
  const short = amounts => has && Object.entries(amounts).find(([name, amount]) => amount > has[name]);
  if (mode === "swap") {
    const [a, b] = [letter(true), letter(false)], quote = chain.quoteSwap(typed, now[a], now[b]);
    if (!quote) return {problem: "Too small or too large"};
    const least = low(quote.out) || 1n;
    return {second: quote.out, details: [["At least", `${chain.show(least, 6)} ${side(false).symbol}`], ["Price impact", `${quote.impact.toFixed(2)}%`], ["Fee for the pool, 0.3%", `${chain.show(quote.fee, 6)} ${side(true).symbol}`]],
      problem: short({[a]: typed}) ? `Not enough ${side(true).symbol}` : null, label: "Swap", opens: [b], build: () => chain.swap(pool, account.address, mine, typed, least, xToY)};
  }
  if (mode === "add") {
    // The other amount follows the pool's price. It may move a little before the trade lands, so its limit is a bit higher.
    const [a, b] = [letter(true), letter(false)], want = (typed * now[b] + now[a] - 1n) / now[a], most = want + want * BigInt($("slip").value) / 10_000n + 1n;
    const limits = {[a]: typed, [b]: most}, quote = chain.quoteAdd(limits.x, limits.y, now);
    if (!quote) return {problem: "Too small"};
    const least = low(quote.shares) || 1n;
    return {second: quote[b], details: [["Your share of the pool after it", `${(Number(((has ? has.shares : 0n) + quote.shares) * 1_000_000n / (now.supply + quote.shares + chain.LOCKED)) / 10_000).toFixed(4)}%`], ["At most", `${chain.show(most, 6)} ${side(false).symbol}`]],
      problem: short({[a]: quote[a], [b]: quote[b]}) ? "Not enough tokens" : null, label: "Add to the pool", opens: ["shares"], build: () => chain.add(pool, account.address, mine, limits.x, limits.y, least)};
  }
  const quote = chain.quoteRemove(typed, now);
  if (!quote) return {problem: "Too small or too large"};
  return {details: [["You get about", `${chain.show(quote.x, 6)} ${pool.x.symbol}`], ["and", `${chain.show(quote.y, 6)} ${pool.y.symbol}`]], problem: short({shares: typed}) ? "Not enough shares" : null, label: "Take out", opens: ["x", "y"],
    build: () => chain.remove(pool, account.address, mine, typed, low(quote.x), low(quote.y))};
}

const say = (text, kind = "") => { $("message").textContent = text; $("message").dataset.kind = kind; };
function pair(name, value) { const line = document.createElement("div"), a = document.createElement("dt"), b = document.createElement("dd"); a.textContent = name; b.textContent = value; line.append(a, b); return line; }
function draw() {
  $("connect").textContent = account ? `${account.address.slice(0, 4)}…${account.address.slice(-4)}` : "Connect wallet";
  const old = now && Date.now() - now.at > 60_000, ready = pool && now && !broken && !old;
  const writable = pool?.writes_enabled === true;
  $("connect").disabled = busy || !writable;
  $("tokens").disabled = !ready || busy || !writable;
  if (!pool) return void ($("go").textContent = broken || "Loading", $("go").disabled = true);
  const removing = mode === "remove", balance = first => !has ? "" : `You have ${chain.show(removing ? has.shares : has[letter(first)], 6)}`;
  $("first-label").textContent = {swap: "You pay", add: "You add", remove: "Shares to give back"}[mode];
  $("second-label").textContent = mode === "add" ? "and about" : "You get about";
  $("first-token").textContent = removing ? "shares" : side(true).symbol; $("second-token").textContent = side(false).symbol;
  $("first-has").textContent = balance(true); $("second-has").textContent = balance(false);
  $("turn").hidden = $("second-box").hidden = removing; $("turn").textContent = mode === "add" ? "+" : "↓";
  const found = plan();
  $("second").textContent = found.second ? chain.show(found.second, 6) : "0";
  $("details").replaceChildren(...(found.details || []).map(one => pair(...one)));
  const go = $("go");
  go.disabled = busy || !ready || !writable || (!!account && (!!found.problem || !has));
  go.textContent = busy ? "Working…" : !ready ? broken || (old ? "No recent answer from Devnet" : "Loading") : !writable ? "Read-only pending requalification" : !account ? "Connect wallet" : found.problem || found.label;
  if (now) {
    $("x-name").textContent = pool.x.name; $("y-name").textContent = pool.y.name;
    $("x").textContent = old ? NONE : chain.show(now.x, 6, 2); $("y").textContent = old ? NONE : chain.show(now.y, 6, 2);
    const solFirst = pool.x.symbol === "tSOL", [sol, usd] = solFirst ? [now.x, now.y] : [now.y, now.x];
    $("price").textContent = old || !sol ? NONE : `1 tSOL = ${chain.show(usd * 1_000_000n / sol, 6, 4)} tUSD`;
    $("share").textContent = has && !old ? `${(Number(has.shares * 1_000_000n / (now.supply + chain.LOCKED)) / 10_000).toFixed(4)}%` : NONE;
  }
}

function disconnect() {
  identity++;
  if (unsubscribe) unsubscribe();
  unsubscribe = null;
  account = wallet = mine = has = null;
}
async function choose() {
  if (busy || pool?.writes_enabled !== true) return;
  if (account) { disconnect(); say(""); return draw(); }
  if (!wallets.size) return say("No Solana wallet found in this browser. Install one, set it to Devnet and load this page again.", "bad");
  $("wallet-list").replaceChildren(...[...wallets.values()].map(one => {
    const button = document.createElement("button");
    button.type = "button"; button.className = "btn"; button.textContent = one.name;
    button.onclick = () => { $("wallets").close(); connect(one); };
    return button;
  }));
  $("wallets").showModal();
}
async function connect(one) {
  try {
    if (busy || pool?.writes_enabled !== true) return;
    const revision = ++identity, answer = await one.features["standard:connect"].connect();
    const found = chain.devnetAccount(one, (answer.accounts || one.accounts)[0]);
    const [x, y, shares] = await Promise.all([pool.x.mint, pool.y.mint, pool.shares].map(mint => chain.walletAccount(found.address, mint)));
    if (revision !== identity) return;
    if (unsubscribe) unsubscribe();
    [wallet, account, mine, has] = [one, found, {x, y, shares}, null];
    unsubscribe = one.features["standard:events"]?.on("change", () => {
      disconnect();
      say("Wallet account or network changed. Reconnect and review your quote.", "bad");
      draw();
    }) || null;
    say("");
    await refresh();
  } catch (error) { disconnect(); say(error.refused || /Devnet|pool|legacy/.test(error.message) ? error.message : "The wallet did not connect.", "bad"); }
  draw();
}

async function send(instructions, done) {
  if (busy || pool?.writes_enabled !== true || !account || !has || broken || !now || Date.now() - now.at > 60_000) return;
  const revision = identity, selected = account, selectedWallet = wallet, payer = selected.address, lamports = has.lamports;
  const unchanged = () => {
    if (identity !== revision || account !== selected || wallet !== selectedWallet || selected.address !== payer
        || !selectedWallet.accounts?.some(one => one.address === payer && one.chains?.includes("solana:devnet")))
      throw new Error("The wallet changed while reviewing the transaction. Nothing was sent.");
    chain.devnetAccount(selectedWallet, selected);
  };
  const verifyNetwork = async () => {
    if (await rpc("getGenesisHash") !== DEVNET) throw new Error("This is not Devnet.");
    unchanged();
  };
  busy = true; say("Checking the trade with Devnet…"); draw();
  try {
    await verifyNetwork();
    if (lamports < 5_000_000n) throw new Error("This wallet needs a little Devnet SOL for fees. Get some free at faucet.solana.com.");
    const latest = (await rpc("getLatestBlockhash", {commitment: "confirmed"})).value;
    if (!Number.isSafeInteger(latest.lastValidBlockHeight) || latest.lastValidBlockHeight < 0) throw new Error("Devnet returned no transaction expiry.");
    const made = chain.transaction(payer, [chain.limit(250_000), ...instructions], latest.blockhash);
    const tried = await rpc("simulateTransaction", text64(made), {encoding: "base64", sigVerify: false, commitment: "confirmed"});
    if (tried.value.err) throw new Error(words(tried.value.err));
    await verifyNetwork();
    say("Your wallet asks you to sign.");
    let result;
    try { result = await selectedWallet.features["solana:signTransaction"].signTransaction({account: selected, transaction: made.slice(), chain: "solana:devnet"}); } catch { throw new Error("You did not sign. Nothing was sent."); }
    unchanged();
    if (!Array.isArray(result) || result.length !== 1) throw new Error("The wallet returned an unexpected response. Nothing was sent.");
    const signed = await chain.verifiedSignedTransaction(made, result[0]?.signedTransaction, payer);
    const height = await rpc("getBlockHeight", {commitment: "confirmed"});
    if (!Number.isSafeInteger(height) || height < 0 || height > latest.lastValidBlockHeight) throw new Error("The transaction expired. Review a fresh quote.");
    await verifyNetwork();
    say("Sending. Waiting for Devnet…");
    const signature = await rpc("sendTransaction", text64(signed), {encoding: "base64", preflightCommitment: "confirmed"});
    let outcome = null;
    for (let i = 0; i < 45 && !outcome; i++) {
      await new Promise(next => setTimeout(next, 1500));
      const status = await rpc("getSignatureStatuses", [signature]).then(answer => answer.value[0], () => null);
      if (status && (status.err || ["confirmed", "finalized"].includes(status.confirmationStatus))) outcome = status;
    }
    if (outcome && outcome.err) throw new Error(words(outcome.err));
    if (outcome) $("first").value = "";
    await refresh().catch(() => {});
    draw();
    say(outcome ? `${done} ` : "No answer yet. It may still go through, so look before you try again. ", outcome ? "good" : "");
    const link = document.createElement("a");
    link.href = `https://explorer.solana.com/tx/${signature}?cluster=devnet`; link.rel = "noopener"; link.textContent = "See it on the explorer";
    $("message").append(link);
  } catch (error) { say(error.message, "bad"); }
  busy = false; draw();
}
const opening = names => names.filter(name => !has.open[name]).map(name => chain.openAccount(account.address, name === "shares" ? pool.shares : pool[name].mint, mine[name]));

$("go").onclick = () => {
  if (busy || pool?.writes_enabled !== true) return;
  if (!account) return choose();
  if (!has || broken) return;
  const found = plan();
  if (!found.problem) send([...opening(found.opens), found.build()], {swap: "Swapped.", add: "Added to the pool.", remove: "Taken out."}[mode]);
};
$("tokens").onclick = async () => {
  if (busy || pool?.writes_enabled !== true) return;
  if (!account) return choose();
  if (!has || broken) return;
  const wanted = ["x", "y"].filter(name => has[name] < FULL);
  if (!wanted.length) return say("These token accounts already hold at least 1,000 of each.");
  send([...opening(wanted), ...wanted.map(name => chain.takeTestTokens(pool, account.address, pool[name].mint, mine[name]))], "You have your test tokens.");
};
$("connect").onclick = choose;
$("turn").onclick = () => { xToY = !xToY; draw(); };
for (const id of ["first", "slip"]) $(id).oninput = () => { say(""); draw(); };
const tabs = ["swap", "add", "remove"];
function pick(name, focus) {
  mode = name; $("first").value = ""; say("");
  for (const one of tabs) { const tab = $(`tab-${one}`), on = one === name; tab.setAttribute("aria-selected", on); tab.tabIndex = on ? 0 : -1; if (on && focus) tab.focus(); }
  $("panel").setAttribute("aria-labelledby", `tab-${name}`);
  draw();
}
for (const name of tabs) {
  $(`tab-${name}`).onclick = () => pick(name);
  $(`tab-${name}`).onkeydown = event => { const step = {ArrowLeft: 2, ArrowRight: 1}[event.key]; if (step) pick(tabs[(tabs.indexOf(name) + step) % 3], true); };
}

async function start() {
  try {
    const config = await (await fetch("/amm-pool.json", {cache: "no-store"})).json();
    if (config.schema !== "crust/amm-pool/v1") throw new Error("The pool's record is unreadable.");
    if (config.network !== "devnet" || config.genesis !== DEVNET) throw new Error("The pool is not on Devnet yet");
    await verifyPoolConfig(config);
    if (await rpc("getGenesisHash") !== DEVNET) throw new Error("This is not Devnet.");
    // tSOL first, whatever order the program keeps.
    xToY = config.x.symbol === "tSOL"; pool = config;
    for (const [name, key] of [["Program", pool.program], ["Pool", pool.pool], ["Test SOL", (xToY ? pool.x : pool.y).mint], ["Test USD", (xToY ? pool.y : pool.x).mint]]) {
      const link = document.createElement("a");
      link.href = `https://explorer.solana.com/address/${key}?cluster=devnet`; link.rel = "noopener"; link.textContent = name;
      $("links").append(link);
    }
  } catch (error) { broken = error.message; return draw(); }
  const again = async () => {
    try { if (!busy) { await refresh(); broken = null; } } catch (error) { broken = error.message; }
    draw();
    setTimeout(again, document.hidden ? 60_000 : 12_000);
  };
  draw(); again();
}
start();
