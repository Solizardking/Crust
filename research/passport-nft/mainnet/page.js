// The page of scripts/passport_mainnet.py. It mints one fixed card, to one fixed wallet, after that wallet signs.
import {encode} from "/amm-chain.js";
import {finish, judge, mint, readAsset, readCard} from "/card.js";
const $ = id => document.getElementById(id), {token, wallet: WALLET} = document.body.dataset, CHAIN = "solana:mainnet";
const el = (tag, props, text) => { const node = document.createElement(tag); for (const [k, v] of Object.entries(props)) node.setAttribute(k, v); node.textContent = text; return node; };
const say = (text, kind = "") => { $("say").textContent = text; $("say").className = kind; };
const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0)), text64 = data => btoa(String.fromCharCode(...data));
const sol = n => `${(n / 1e9).toFixed(9).replace(/0+$/, "")} SOL`, wait = ms => new Promise(done => setTimeout(done, ms));
let card = null, wallet = null, account = null, pair = null, address = "", cost = null, step = "connect";

async function ask(path, body) {
  let r;
  try { r = await fetch(path, {method: "POST", headers: {"content-type": "application/json", "x-token": token}, body: JSON.stringify(body)}); }
  catch { throw new Error("The program on your computer stopped. Start it again, then load this page again."); }
  const answer = await r.json().catch(() => ({stop: "This page is out of date. Load it again."}));
  if (!r.ok) throw new Error(answer.stop);
  return answer;
}
function draw(busy = false, made = null) {
  $("facts").replaceChildren(...[["Name", card.name], ["Goes to", WALLET], ["Metadata", card.uri], ["Evidence", card.evidence], ["Card address", made?.asset || address || "Made when you connect"],
    ["Can it change?", "Yes. You can still change its name and the file it points to, because it isn’t locked."]].flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]),
    el("dt", {}, made ? "Cost" : "Total cost"), el("dd", {class: "cost"}, made ? sol(made.cost_lamports) : cost ? `${sol(cost)}, with network and Metaplex fees` : "Shown when you connect"));
  $("go").hidden = Boolean(made); $("go").disabled = busy;
  $("go").textContent = busy ? "Working…" : step === "connect" ? "Connect your wallet" : `Sign and pay ${sol(cost)}`;
}
const wallets = new Set(), register = (...found) => { found.forEach(one => wallets.add(one)); return () => {}; };
const usable = one => one?.chains?.includes(CHAIN) && one.features?.["standard:connect"] && one.features?.["solana:signTransaction"];

async function connect() {
  const found = [...wallets].filter(usable);
  if (!found.length) throw new Error("No Solana wallet was found. Open this page in the browser that has Backpack.");
  for (const one of found.sort((a, b) => (b.name === "Backpack") - (a.name === "Backpack"))) {
    const accounts = (await one.features["standard:connect"].connect().catch(() => ({accounts: []}))).accounts, mine = accounts.find(a => a.address === WALLET && a.chains.includes(CHAIN));
    if (mine) { [wallet, account] = [one, mine]; break; }
  }
  if (!account) throw new Error(`This isn’t the wallet for this card. Switch to ${WALLET.slice(0, 4)}…${WALLET.slice(-4)} on Mainnet and try again.`);
  try { pair = await crypto.subtle.generateKey({name: "Ed25519"}, false, ["sign", "verify"]); } catch { throw new Error("This browser can’t make a new address. Update it and try again."); }
  address = encode(new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey)));
  say("Checking Mainnet, the program and the card’s files.");
  cost = (await ask("/prepare", {asset: address})).cost; step = "sign";
  say("Everything matches. Check the details above. Your wallet asks you once more.");
}
async function sign() {
  say("Checking once more.");
  const fresh = await ask("/prepare", {asset: address}), made = mint(WALLET, address, card.name, card.uri, fresh.blockhash);
  if (text64(made.subarray(129)) !== fresh.message) throw new Error("The two copies of the transaction differ. Nothing was sent.");
  if (fresh.cost !== cost) { cost = fresh.cost; throw new Error("The cost changed. Check it and press the button again."); }
  say("Your wallet asks you to sign.");
  let signed;
  try { signed = (await wallet.features["solana:signTransaction"].signTransaction({account, transaction: made, chain: CHAIN}))[0].signedTransaction; } catch { throw new Error("You did not sign. Nothing was sent."); }
  const all = await finish(made, signed, WALLET, pair);
  say("Sent. Waiting for Solana to finalize it. Leave this page open.");
  await follow(await ask("/send", {tx: text64(all)}));
}
async function follow(now) {
  for (let i = 0; now.state === "sent" && i < 100; i++) { draw(true, now); await wait(2500); now = await ask("/status", {}).catch(error => { if (/busy|No answer/.test(error.message)) return now; throw error; }); }
  draw(false, now);
  if (now.state !== "finalized") return say("It isn’t finalized yet. Load this page again in a minute. It can’t be minted twice.");
  const verdict = judge(readAsset(Uint8Array.from(now.account.match(/../g), x => parseInt(x, 16))), now.owner, card, WALLET);
  verdict === "original" ? say(`Your card is on Mainnet. The network’s copy matches the card, read at slot ${now.read_slot.toLocaleString("en-US")}.`, "good") : say("Something is on Mainnet at this address, but it doesn’t match the card. Send us the receipt.", "bad");
  $("links").replaceChildren(el("a", {href: `https://explorer.solana.com/address/${now.asset}`, rel: "noopener noreferrer", target: "_blank"}, "Open it in Solana Explorer"), ` Receipt: ${now.receipt}`); $("links").hidden = false;
}
async function run(work) {
  draw(true);
  try { await work(); if ($("go").hidden) return; } catch (error) {
    say(error.message, "bad");
    const now = await ask("/status", {}).catch(() => ({state: "none"}));
    if (now.state !== "none") return follow(now).catch(again => say(again.message, "bad"));
  }
  draw();
}
addEventListener("wallet-standard:register-wallet", event => { if (typeof event.detail === "function") event.detail({register}); });
dispatchEvent(new CustomEvent("wallet-standard:app-ready", {detail: {register}}));
$("go").onclick = () => run(step === "connect" ? connect : sign);
try {
  const get = async path => new Uint8Array(await (await fetch(path)).arrayBuffer());
  card = await readCard(await get("/card.json"), await get("/card.svg"));
  const now = await ask("/status", {});
  now.state === "none" ? draw() : await follow(now);
} catch (error) { if (card) draw(); say(error.message, "bad"); }
