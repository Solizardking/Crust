// crust.trade/mint. The wallet signs, the browser sends to Devnet, and what comes back is read from the network and compared.
import {encode} from "/amm-chain.js";
import {judge, mint, finish, readAsset, readCard} from "/card.js";
const $ = id => document.getElementById(id), DEVNET = "https://api.devnet.solana.com", CHAIN = "solana:devnet", HASH = /^[0-9a-f]{64}$/;
let list = null, issued = null, card = null, wallet = null, account = null, busy = false, turn = 0;
const el = (tag, props = {}, ...kids) => { const node = document.createElement(tag); for (const [k, v] of Object.entries(props)) node.setAttribute(k, v); node.append(...kids.filter(Boolean)); return node; };
const say = (text, kind = "") => { $("say").textContent = text; $("say").className = kind; };
const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0)), text64 = data => btoa(String.fromCharCode(...data));

async function rpc(method, ...params) {
  let r;
  try { r = await fetch(DEVNET, {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify({jsonrpc: "2.0", id: 1, method, params}), signal: AbortSignal.timeout(15000)}); }
  catch { throw new Error("Devnet did not answer. Try again in a minute."); }
  const answer = await r.json().catch(() => ({}));
  if (!r.ok || answer.error || !("result" in answer)) throw new Error(r.status === 429 ? "Devnet is busy. Try again in a minute." : "Devnet refused the request: " + (answer.error?.message || r.status));
  return answer.result;
}
async function file(name) {
  const r = await fetch("/cards/" + name);
  if (!r.ok) throw new Error("That card’s files didn’t load. Try again in a minute.");
  return new Uint8Array(await r.arrayBuffer());
}
const isUsable = one => one && typeof one.name === "string" && Array.isArray(one.chains) && one.chains.includes(CHAIN) && one.features?.["standard:connect"] && one.features?.["solana:signTransaction"];

function draw() {
  $("facts").replaceChildren(...(card ? [["Evidence", card.evidence], ["Metadata SHA-256", card.digest], ["Address of the metadata", card.uri], ["Your copy", "Holds the same picture and metadata. It is not an original, because Crust didn’t mint it."]] : []).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
  $("go").disabled = busy || !card;
  $("go").textContent = busy ? "Working…" : account ? "Mint a copy on Devnet" : "Connect a wallet";
  $("leave").hidden = !account;
  $("leave").textContent = account ? `Disconnect ${account.address.slice(0, 4)}…${account.address.slice(-4)}` : "";
}
function show(found, art) {
  card = found;
  $("art").src = "data:image/svg+xml;base64," + text64(art);
  $("art").alt = found.name; $("art").hidden = false;
  draw();
}
async function choose(id) {
  const mine = ++turn, entry = list.cards[id];
  if (!entry) return;
  card = null; say(""); draw();
  try {
    const [json, art] = await Promise.all([file(entry.card + ".json"), file(entry.art + ".svg")]), found = await readCard(json, art);
    if (found.digest !== entry.card || !found.reviewed) throw new Error("That card’s files are not the listed ones, so it isn’t offered.");
    if (mine === turn) show(found, art);
  } catch (error) { if (mine === turn) say(error.message, "bad"); }
}
async function own(files) {
  const mine = ++turn, json = files.find(f => f.name.endsWith(".json")), art = files.find(f => f.name.endsWith(".svg"));
  if (files.length !== 2 || !json || !art || json.size > 200_000 || art.size > 200_000) return say("Choose two files together: the metadata (.json) and the picture (.svg).", "bad");
  try {
    const picture = new Uint8Array(await art.arrayBuffer()), found = await readCard(new Uint8Array(await json.arrayBuffer()), picture);
    if (found.reviewed && !Object.values(list.cards).some(c => c.card === found.digest)) throw new Error("This file says that Crust reviewed it, and it isn’t in our list. It can’t be minted here.");
    if (mine !== turn) return;
    say(`Before you mint, make sure the metadata opens at ${found.uri}`); show(found, picture);
  } catch (error) { say(error instanceof SyntaxError || error instanceof TypeError ? "These two files are not one card." : error.message, "bad"); }
}

async function connect(one) {
  try {
    const found = (await one.features["standard:connect"].connect()).accounts.find(a => a.chains.includes(CHAIN));
    if (!found) throw new Error("This wallet offers no Devnet account. Switch it to Devnet and try again.");
    [wallet, account] = [one, found]; say("");
  } catch (error) { say(/Devnet/.test(error.message) ? error.message : "The wallet did not connect.", "bad"); }
  draw();
}
const wallets = new Map(), register = (...found) => { found.filter(isUsable).forEach(one => wallets.set(one.name, one)); return () => {}; };
function pick() {
  if (!wallets.size) return say("No Solana wallet with Devnet was found in this browser. Install one, such as Backpack, and load this page again.", "bad");
  $("wallet-list").replaceChildren(...[...wallets.values()].map(one => { const b = el("button", {class: "btn", type: "button"}, one.name); b.onclick = () => { $("wallets").close(); connect(one); }; return b; }));
  $("wallets").showModal();
}

async function go() {
  if (!account) return pick();
  busy = true; draw();
  let sent = null;
  try {
    if (await rpc("getGenesisHash") !== issued.networks.devnet.genesis) throw new Error("This is not Devnet, so nothing was made.");
    let pair;
    try { pair = await crypto.subtle.generateKey({name: "Ed25519"}, false, ["sign", "verify"]); } catch { throw new Error("This browser can’t make a new address. Update it and try again."); }
    const address = encode(new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey)));
    const made = mint(account.address, address, card.name, card.uri, (await rpc("getLatestBlockhash", {commitment: "confirmed"})).value.blockhash);
    const tried = (await rpc("simulateTransaction", text64(made), {encoding: "base64", sigVerify: false, commitment: "confirmed"})).value;
    if (tried.err) throw new Error(tried.err === "AccountNotFound" || /Insufficient|"Custom":1\b/.test(JSON.stringify(tried.err)) ? "This wallet needs a little Devnet SOL. Get some free at faucet.solana.com." : "Devnet would refuse this. Nothing was sent.");
    say("Your wallet asks you to sign.");
    let signed;
    try { signed = (await wallet.features["solana:signTransaction"].signTransaction({account, transaction: made, chain: CHAIN}))[0].signedTransaction; } catch { throw new Error("You did not sign. Nothing was sent."); }
    const all = await finish(made, signed, account.address, pair);
    sent = address;
    const signature = await rpc("sendTransaction", text64(all), {encoding: "base64", preflightCommitment: "confirmed"});
    say("Sent. Waiting for Devnet to finalize it, which takes about 15 seconds.");
    for (let i = 0; i < 40; i++) {
      await new Promise(done => setTimeout(done, 1500));
      const now = (await rpc("getSignatureStatuses", [signature]).catch(() => null))?.value[0];
      if (now?.err) throw new Error("Devnet refused it. No card was made.");
      if (now?.confirmationStatus === "finalized") { say(`Your card is on Devnet: ${address}`); $("address").value = address; await check(address); sent = null; break; }
    }
    if (sent) say(`Devnet hasn’t finalized it yet. Check it below in a minute: ${address}`);
  } catch (error) { say(sent && /did not answer|busy/.test(error.message) ? `Devnet stopped answering after it was sent. Before you try again, check this address below: ${sent}` : error.message, "bad"); }
  busy = false; draw();
}

const WORDS = {original: ["good", "This is an original.", "Crust’s wallet minted it, and the metadata and the picture are the listed ones."],
  copy: ["copy", "This is a copy.", "The files are intact, but this card isn’t from Crust’s wallet or isn’t about a reviewed passport."],
  changed: ["bad", "The card and its files differ.", "Its name or its address doesn’t match the metadata."],
  unknown: ["bad", "We can’t confirm this card.", "It isn’t one of our cards, or it has a form that this page doesn’t read. That says nothing good or bad about it."]};
async function check(address) {
  $("found").replaceChildren(el("p", {}, "Reading Devnet."));
  try {
    if (await rpc("getGenesisHash") !== issued.networks.devnet.genesis) throw new Error("The server that answered is not Devnet.");
    const {context, value} = await rpc("getAccountInfo", address, {encoding: "base64", commitment: "finalized"}).catch(error => { throw /Invalid param/.test(error.message) ? new Error("That isn’t a Solana address.") : error; });
    if (!value) throw new Error("Devnet has no account at this address. If you just made it, wait a minute.");
    const asset = readAsset(bytes(value.data[0])), at = asset && /\/([0-9a-f]{64})\.json$/.exec(asset.uri)?.[1];
    let found = card && card.digest === at ? card : null;
    const listed = Object.values(list.cards).find(c => c.card === at);
    if (listed) found = await readCard(...await Promise.all([file(listed.card + ".json"), file(listed.art + ".svg")]));
    const verdict = judge(asset, value.owner, found, issued.networks.devnet.issuer), [kind, title, why] = WORDS[verdict];
    const gone = issued.events.some(e => e.event !== "issue" && e.card === at);
    const facts = asset && value.owner === issued.program ? [["Name", asset.name], ["Held by", asset.owner], ["Minted by", asset.authority], ["Metadata", asset.uri], ["Can its minter still change it?", asset.locked ? "No, it is locked." : "Yes. Name and address are not locked."],
      ["Read", `Finalized slot ${context.slot.toLocaleString("en-US")}, through one RPC server`]] : [];
    $("found").replaceChildren(el("h3", {class: kind}, title), el("p", {}, why), gone ? el("p", {class: "bad"}, "Crust has withdrawn or replaced this card.") : null, el("dl", {class: "kv"}, ...facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
      found?.reviewed ? el("p", {}, el("a", {href: "/proofs#" + (Object.entries(list.cards).find(([, c]) => c.card === found.digest)?.[0] || "")}, "Open the passport")) : "");
  } catch (error) { $("found").replaceChildren(el("p", {class: "bad"}, error.message)); }
}

async function start() {
  try {
    [list, issued] = await Promise.all(["index.json", "issued.json"].map(async name => { const r = await fetch("/cards/" + name); if (!r.ok) throw new Error(); return r.json(); }));
    if (list.schema !== "crust/passport-cards/v1" || issued.schema !== "crust/passport-issued/v1" || !Object.values(list.cards).every(c => HASH.test(c.card) && HASH.test(c.art))) throw new Error();
  } catch { return say("The cards didn’t load. Reload the page to try again.", "bad"); }
  $("card").replaceChildren(...Object.entries(list.cards).map(([id, c]) => el("option", {value: id}, c.title)));
  const wanted = () => { const id = location.hash.slice(1); $("card").value = list.cards[id] ? id : "764e8a0faf4479e4d5cc979cd556e3e4fce1220571f75e4f0d09492761e2d44a"; if (!$("card").value) $("card").selectedIndex = 0; choose($("card").value); };
  $("card").onchange = () => choose($("card").value);
  $("own").onchange = () => own([...$("own").files]);
  $("go").onclick = go;
  $("leave").onclick = () => { wallet = account = null; say(""); draw(); };
  $("check").onsubmit = event => { event.preventDefault(); check($("address").value.trim()); };
  addEventListener("hashchange", wanted);
  addEventListener("wallet-standard:register-wallet", event => { if (typeof event.detail === "function") event.detail({register}); });
  dispatchEvent(new CustomEvent("wallet-standard:app-ready", {detail: {register}}));
  wanted();
}
start();
