import * as chain from "./amm-chain.js";

const NODE = "https://api.devnet.solana.com", FULL = 1_000_000_000n, NONE = "–";
export const DEVNET = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG";
export const DEVNET_CHAIN = "solana:devnet";

const $ = id => document.getElementById(id);
const REASON = {101: "An account is not the pool's own.", 102: "The amount is too small or too large for this pool.", 103: "The price moved further than you accept. Try again, or accept more.", 105: "You already have 1,000 of this test token.", 1: "Your wallet does not have enough tokens."};
let pool = null, now = null, wallet = null, account = null, mine = null, has = null, mode = "swap", xToY = true, busy = false, broken = null;

export const hasDevnetChain = chains => Array.isArray(chains) && chains.includes(DEVNET_CHAIN);
export const isUsableWallet = one => !!(one && one.features && one.features["standard:connect"] && one.features["solana:signTransaction"] && hasDevnetChain(one.chains));

export async function assertDevnet({pool: cfg, wallet: w, account: acct, rpc: rpcCall}) {
  if (!hasDevnetChain(w && w.chains)) throw new Error("Your wallet does not support Solana Devnet (solana:devnet required). Switch to Devnet and reconnect.");
  if (!hasDevnetChain(acct && acct.chains)) throw new Error("Connected wallet account is not on Solana Devnet (solana:devnet required). Switch to Devnet and reconnect.");
  if (!cfg || cfg.genesis !== DEVNET) throw new Error("Pool configuration genesis hash does not match Solana Devnet. Refused.");
  const genesis = await rpcCall("getGenesisHash");
  if (genesis !== DEVNET) throw new Error("RPC node genesis hash does not match Solana Devnet. Refused.");
}

function readCompactU16(buf, offset) {
  if (offset >= buf.length) throw new Error("Transaction is truncated.");
  let value = 0, shift = 0, pos = offset;
  for (let i = 0; i < 3; i++) {
    if (pos >= buf.length) throw new Error("Transaction is truncated.");
    const byte = buf[pos++];
    value |= (byte & 0x7f) << shift;
    if ((byte & 0x80) === 0) return {value, next: pos};
    shift += 7;
  }
  throw new Error("Transaction has an invalid compact-u16 length.");
}

const bytesEqual = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);

export function parseTransaction(txBytes) {
  if (!(txBytes instanceof Uint8Array) || txBytes.length < 68) throw new Error("Transaction bytes are invalid or truncated.");
  const {value: sigCount, next: sigStart} = readCompactU16(txBytes, 0);
  if (sigCount < 1) throw new Error("Transaction has no signature slots.");
  const msgStart = sigStart + sigCount * 64;
  if (msgStart >= txBytes.length) throw new Error("Transaction is missing message bytes.");
  const signatures = [];
  for (let i = 0; i < sigCount; i++) signatures.push(txBytes.subarray(sigStart + i * 64, sigStart + (i + 1) * 64));
  const message = txBytes.subarray(msgStart);
  // Legacy message header: [numRequiredSignatures, numReadonlySigned, numReadonlyUnsigned]
  if (message.length < 4 || (message[0] & 0x80) !== 0) throw new Error("Unsupported or truncated transaction message.");
  if (message[0] !== sigCount) throw new Error("Transaction signature count does not match message header.");
  const {value: acctCount, next: acctsStart} = readCompactU16(message, 3);
  if (acctCount < sigCount || acctsStart + acctCount * 32 > message.length) throw new Error("Transaction account keys are truncated.");
  const feePayerBytes = message.subarray(acctsStart, acctsStart + 32);
  return {sigCount, signatures, message, feePayerBytes};
}

export async function verifySignedTransaction(simulatedTx, signedTx, feePayerAddress, {decode = chain.decode, cryptoObj = globalThis.crypto} = {}) {
  const sim = parseTransaction(simulatedTx);
  const sig = parseTransaction(signedTx);
  if (sim.sigCount !== 1 || sig.sigCount !== 1) throw new Error("Signed transaction signature count does not match the simulated transaction. Refused to send.");
  if (!bytesEqual(sim.message, sig.message)) throw new Error("Signed transaction message does not match the simulated transaction (accounts, instructions, blockhash, or fee payer changed). Refused to send.");
  const expectedPayer = decode(feePayerAddress);
  if (!bytesEqual(sig.feePayerBytes, expectedPayer)) throw new Error("Signed transaction fee payer does not match the connected account. Refused to send.");
  const feePayerSig = sig.signatures[0];
  if (feePayerSig.length !== 64 || feePayerSig.every(b => b === 0)) throw new Error("Signed transaction is missing a fee-payer signature. Refused to send.");
  if (!cryptoObj || !cryptoObj.subtle) throw new Error("WebCrypto is unavailable to verify the fee-payer signature. Refused to send.");
  let verified = false;
  try {
    const key = await cryptoObj.subtle.importKey("raw", sig.feePayerBytes, {name: "Ed25519"}, false, ["verify"]);
    verified = await cryptoObj.subtle.verify({name: "Ed25519"}, key, feePayerSig, sig.message);
  } catch {
    throw new Error("Could not verify the fee-payer Ed25519 signature. Refused to send.");
  }
  if (!verified) throw new Error("Signed transaction carries an invalid fee-payer signature. Refused to send.");
  return {message: sig.message, signature: feePayerSig};
}

const bytes = text => Uint8Array.from(atob(text), letter => letter.charCodeAt(0));
const text64 = data => btoa(Array.from(data, byte => String.fromCharCode(byte)).join(""));

export function words(error) {
  if (!error) return "";
  const custom = error.InstructionError && error.InstructionError[1] && error.InstructionError[1].Custom;
  if (REASON[custom]) return REASON[custom];
  if (JSON.stringify(error).includes("BlockhashNotFound")) return "It took too long. Try again.";
  return error === "AccountNotFound" || JSON.stringify(error).includes("InsufficientFunds") ? "This wallet needs a little Devnet SOL for fees." : "Devnet refused this trade.";
}

export async function executeSwapTransaction({
  pool: cfg,
  wallet: w,
  account: acct,
  instructions,
  rpc: rpcCall,
  buildTx = chain.transaction,
  limitIx = chain.limit,
  decode = chain.decode,
  cryptoObj = globalThis.crypto,
  onStage = () => {},
}) {
  await assertDevnet({pool: cfg, wallet: w, account: acct, rpc: rpcCall});
  const latest = (await rpcCall("getLatestBlockhash", {commitment: "confirmed"})).value;
  const made = buildTx(acct.address, [limitIx(250_000), ...instructions], latest.blockhash);
  const {message: simulatedMessage} = parseTransaction(made);
  const tried = await rpcCall("simulateTransaction", text64(made), {encoding: "base64", sigVerify: false, commitment: "confirmed"});
  if (tried.value.err) throw new Error(words(tried.value.err));
  onStage("sign");
  let signed;
  try {
    const out = await w.features["solana:signTransaction"].signTransaction({account: acct, transaction: made, chain: DEVNET_CHAIN});
    signed = out && out[0] && out[0].signedTransaction;
  } catch {
    throw new Error("You did not sign. Nothing was sent.");
  }
  await verifySignedTransaction(made, signed, acct.address, {decode, cryptoObj});
  await assertDevnet({pool: cfg, wallet: w, account: acct, rpc: rpcCall});
  onStage("send");
  const signature = await rpcCall("sendTransaction", text64(signed), {encoding: "base64", preflightCommitment: "confirmed"});
  return {signature, signed, made, simulatedMessage};
}

const wallets = new Map();
const register = (...found) => { found.filter(isUsableWallet).forEach(one => wallets.set(one.name, one)); return () => {}; };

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
const amountIn = value => value ? chain.readLittle(bytes(value.data[0]), 64, 8) : 0n;

async function refresh() {
  const keys = [pool.pool, pool.shares, ...(account ? [mine.x, mine.y, mine.shares, account.address] : [])], who = account;
  const {value} = await rpc("getMultipleAccounts", keys, {encoding: "base64", commitment: "confirmed"});
  if (!value[0] || value[0].owner !== pool.program || !value[1] || value[1].owner !== chain.TOKEN) throw new Error("The pool is not where it should be.");
  const found = {...chain.readPool(bytes(value[0].data[0]), pool), supply: chain.readLittle(bytes(value[1].data[0]), 36, 8), at: Date.now()};
  if (who !== account) return;
  now = found;
  has = account ? {x: amountIn(value[2]), y: amountIn(value[3]), shares: amountIn(value[4]), open: {x: !!value[2], y: !!value[3], shares: !!value[4]}, lamports: value[5] ? BigInt(value[5].lamports) : 0n} : null;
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
  $("tokens").disabled = !ready || busy;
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
  go.disabled = busy || !ready || (!!account && !!found.problem);
  go.textContent = busy ? "Working…" : !ready ? broken || (old ? "No recent answer from Devnet" : "Loading") : !account ? "Connect wallet" : found.problem || found.label;
  if (now) {
    $("x-name").textContent = pool.x.name; $("y-name").textContent = pool.y.name;
    $("x").textContent = old ? NONE : chain.show(now.x, 6, 2); $("y").textContent = old ? NONE : chain.show(now.y, 6, 2);
    const solFirst = pool.x.symbol === "tSOL", [sol, usd] = solFirst ? [now.x, now.y] : [now.y, now.x];
    $("price").textContent = old || !sol ? NONE : `1 tSOL = ${chain.show(usd * 1_000_000n / sol, 6, 4)} tUSD`;
    $("share").textContent = has && !old ? `${(Number(has.shares * 1_000_000n / (now.supply + chain.LOCKED)) / 10_000).toFixed(4)}%` : NONE;
  }
}

async function choose() {
  if (account) { account = wallet = mine = has = null; say(""); return draw(); }
  if (!wallets.size) return say("No Solana Devnet wallet found in this browser. Install one, set it to Devnet and load this page again.", "bad");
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
    if (!hasDevnetChain(one && one.chains)) throw new Error("Your wallet does not support Solana Devnet (solana:devnet required). Switch to Devnet and reconnect.");
    const answer = await one.features["standard:connect"].connect(), found = (answer.accounts || one.accounts)[0];
    if (!found || !hasDevnetChain(found.chains)) throw new Error("Connected wallet account is not on Solana Devnet (solana:devnet required). Switch to Devnet and reconnect.");
    chain.decode(found.address);
    const [x, y, shares] = await Promise.all([pool.x.mint, pool.y.mint, pool.shares].map(mint => chain.walletAccount(found.address, mint)));
    [wallet, account, mine] = [one, found, {x, y, shares}];
    say("");
    await refresh();
  } catch (error) { say(error.refused || /Devnet|pool/.test(error.message) ? error.message : "The wallet did not connect.", "bad"); }
  draw();
}

async function send(instructions, done) {
  if (busy) return;
  busy = true; say("Checking the trade with Devnet…"); draw();
  try {
    if (has.lamports < 5_000_000n) throw new Error("This wallet needs a little Devnet SOL for fees. Get some free at faucet.solana.com.");
    const {signature} = await executeSwapTransaction({
      pool, wallet, account, instructions, rpc,
      onStage: stage => {
        if (stage === "sign") say("Your wallet asks you to sign.");
        if (stage === "send") say("Sent. Waiting for Devnet…");
      },
    });
    let result = null;
    for (let i = 0; i < 45 && !result; i++) {
      await new Promise(next => setTimeout(next, 1500));
      const status = await rpc("getSignatureStatuses", [signature]).then(answer => answer.value[0], () => null);
      if (status && (status.err || ["confirmed", "finalized"].includes(status.confirmationStatus))) result = status;
    }
    if (result && result.err) throw new Error(words(result.err));
    if (result) $("first").value = "";
    await refresh().catch(() => {});
    draw();
    say(result ? `${done} ` : "No answer yet. It may still go through, so look before you try again. ", result ? "good" : "");
    const link = document.createElement("a");
    link.href = `https://explorer.solana.com/tx/${signature}?cluster=devnet`; link.rel = "noopener"; link.textContent = "See it on the explorer";
    $("message").append(link);
  } catch (error) { say(error.message, "bad"); }
  busy = false; draw();
}
const opening = names => names.filter(name => !has.open[name]).map(name => chain.openAccount(account.address, name === "shares" ? pool.shares : pool[name].mint, mine[name]));

async function start() {
  try {
    const config = await (await fetch("/amm-pool.json", {cache: "no-store"})).json();
    if (config.schema !== "crust/amm-pool/v1") throw new Error("The pool's record is unreadable.");
    if (config.network !== "devnet" || config.genesis !== DEVNET) throw new Error("The pool is not on Devnet yet");
    // tSOL first, whatever order the program keeps.
    const solIsX = config.x.symbol === "tSOL";
    xToY = config.x.symbol === "tSOL"; pool = config;
    // A link may fill in a swap. The visitor still reads it, presses the button and signs.
    const asked = new URLSearchParams(location.search);
    if (["tSOL", "tUSD"].includes(asked.get("pay"))) xToY = pool.x.symbol === asked.get("pay");
    if (chain.parse(asked.get("amount") || "", 6)) $("first").value = asked.get("amount").trim();
    for (const [name, key] of [["Program", pool.program], ["Pool", pool.pool], ["Test SOL", (solIsX ? pool.x : pool.y).mint], ["Test USD", (solIsX ? pool.y : pool.x).mint]]) {
      const link = document.createElement("a");
      link.href = `https://explorer.solana.com/address/${key}?cluster=devnet`; link.rel = "noopener"; link.textContent = name;
      $("links").append(link);
    }
  } catch (error) { broken = error.message; return draw(); }
  const again = async () => {
    try { if (!busy) await refresh(); broken = null; } catch (error) { if (!now) broken = error.message; }
    draw();
    setTimeout(again, document.hidden ? 60_000 : 12_000);
  };
  draw(); again();
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  addEventListener("wallet-standard:register-wallet", event => { if (typeof event.detail === "function") event.detail({register}); });
  dispatchEvent(new CustomEvent("wallet-standard:app-ready", {detail: {register}}));

  $("go").onclick = () => {
    if (!account) return choose();
    const found = plan();
    if (!found.problem) send([...opening(found.opens), found.build()], {swap: "Swapped.", add: "Added to the pool.", remove: "Taken out."}[mode]);
  };
  $("tokens").onclick = async () => {
    if (!account) return choose();
    const wanted = ["x", "y"].filter(name => has[name] < FULL);
    if (!wanted.length) return say("You already have 1,000 of each.");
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
  start();
}
