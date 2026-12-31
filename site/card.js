// A proof passport card on Solana: the one instruction that mints it, and the check of what the network holds.
// PassportNft/Asset.lean and Policy.lean describe the same bytes and the same decision. This file has no key and no page.
import {decode, encode, join, limit, little} from "/amm-chain.js";
export const CORE = "CoREENxT6tW1HoK8ypY1SxRMZTcVPm7R94rH4PZNhX7d", SYSTEM = "11111111111111111111111111111111";
const utf8 = new TextEncoder(), HEX = /^(?:[0-9a-f]{2})*$/;
export const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
export const sha256 = async bytes => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
const field = bytes => join(little(bytes.length, 4), bytes);
const same = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

/** Core's createV1 with no plugin: the payer becomes the holder and the update authority. */
export const create = (payer, asset, name, uri) => ({program: CORE, data: join(Uint8Array.of(0, 0), field(utf8.encode(name)), field(utf8.encode(uri)), Uint8Array.of(1, 0, 0, 0, 0)),
  accounts: [[asset, 1, 1], [CORE], [CORE], [payer, 1, 1], [CORE], [CORE], [SYSTEM], [CORE]]});

/** A legacy transaction with two empty signatures: the payer's, then the new address's. */
export function transaction(payer, asset, instructions, blockhash) {
  const keys = [payer, asset];
  for (const one of instructions) for (const key of [...one.accounts.map(a => a[0]), one.program]) if (!keys.includes(key)) keys.push(key);
  if (payer === asset || instructions.some(one => one.accounts.some(([key, signs, writes]) => (signs || writes) && key !== payer && key !== asset))) throw new Error("only the wallet and the new card may sign or change");
  const message = join(Uint8Array.of(2, 0, keys.length - 2, keys.length), ...keys.map(decode), decode(blockhash), Uint8Array.of(instructions.length),
    ...instructions.flatMap(one => [Uint8Array.of(keys.indexOf(one.program), one.accounts.length, ...one.accounts.map(a => keys.indexOf(a[0]))),
      one.data.length < 128 ? Uint8Array.of(one.data.length) : Uint8Array.of(one.data.length & 127 | 128, one.data.length >> 7), one.data]));
  return join(Uint8Array.of(2), new Uint8Array(128), message);
}
export const mint = (payer, asset, name, uri, blockhash) => transaction(payer, asset, [limit(60_000), create(payer, asset, name, uri)], blockhash);

/** Put the new card's signature beside the wallet's. A wallet that changed anything else is refused. */
export async function finish(made, signed, payer, pair) {
  if (!(signed instanceof Uint8Array) || !same(made.subarray(129), signed.subarray(129)) || signed[0] !== 2) throw new Error("The wallet changed the transaction. Nothing was sent.");
  const message = made.subarray(129), first = signed.subarray(1, 65);
  const key = await crypto.subtle.importKey("raw", decode(payer), {name: "Ed25519"}, false, ["verify"]);
  if (!await crypto.subtle.verify({name: "Ed25519"}, key, first, message)) throw new Error("The wallet’s signature is not valid. Nothing was sent.");
  return join(Uint8Array.of(2), first, new Uint8Array(await crypto.subtle.sign({name: "Ed25519"}, pair.privateKey, message)), message);
}

/** The account of a card, or null. Only a plain asset, or one with nothing but the metadata lock, is read. */
export function readAsset(bytes) {
  let at = 0;
  const take = n => { if (at + n > bytes.length) throw new Error("cut off"); at += n; return bytes.subarray(at - n, at); };
  const size = () => { const b = take(4); return b[0] + b[1] * 256 + b[2] * 65536 + b[3] * 16777216; };
  try {
    if (take(1)[0] !== 1) return null;
    const owner = encode(take(32));
    if (take(1)[0] !== 1) return null;
    const authority = encode(take(32)), words = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}), name = words.decode(take(size())), uri = words.decode(take(size()));
    if (take(1)[0] !== 0) return null;
    const rest = bytes.subarray(at), lock = join(Uint8Array.of(3), little(at + 10, 8), Uint8Array.of(12, 4, 1, 0, 0, 0, 12, 2), little(at + 9, 8), new Uint8Array(4));
    return rest.length === 0 || same(rest, lock) ? {owner, authority, name, uri, locked: rest.length > 0} : null;
  } catch { return null; }
}

/** Is this file what its address says, and does it name this picture? The commitment's last 32 bytes are the picture's hash. */
export async function readCard(json, art) {
  const data = JSON.parse(new TextDecoder("utf-8", {fatal: true}).decode(json)), digest = await sha256(json), picture = await sha256(art), raw = data.commitment;
  const reviewed = typeof raw === "string" && HEX.test(raw) && raw.startsWith("1500000063727573742f70617373706f72742d6e66742f763101000000") ? {"00": true, "01": false}[raw.slice(58, 60)] : undefined;
  if (reviewed === undefined || raw.slice(-64) !== picture || typeof data.name !== "string" || typeof data.image !== "string" || !data.image.startsWith("https://") || !data.image.endsWith(`/${picture}.svg`)) throw new Error("These two files are not one card.");
  return {name: data.name, uri: data.image.slice(0, -(picture.length + 4)) + digest + ".json", digest, art: picture, reviewed, evidence: String(data.attributes?.[0]?.value), url: data.external_url};
}

/** What a card on the network is: "original", "copy", "changed" or "unknown". Anything that can't be read is unknown. */
export function judge(asset, owner, card, issuer) {
  if (!asset || owner !== CORE || !card) return "unknown";
  if (asset.uri !== card.uri || asset.name !== card.name) return "changed";
  return asset.authority === issuer && card.reviewed ? "original" : "copy";
}
