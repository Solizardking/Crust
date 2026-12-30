// What the swap page needs from Solana, and no more: addresses, instructions, one kind of transaction, and the pool's numbers.
// It has no key. Whole numbers are BigInt from end to end.
const ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
export const TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", SYSTEM = "11111111111111111111111111111111";
export const ASSOCIATED = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", BUDGET = "ComputeBudget111111111111111111111111111111";
export const LOCKED = 1000n;
const P = 2n ** 255n - 19n;

export function decode(text) {
  let value = 0n;
  for (const letter of text) {
    const digit = ALPHABET.indexOf(letter);
    if (digit < 0) throw new Error("not an address");
    value = value * 58n + BigInt(digit);
  }
  const bytes = new Uint8Array(32);
  for (let i = 31; i >= 0; i--) { bytes[i] = Number(value & 255n); value >>= 8n; }
  if (value || encode(bytes) !== text) throw new Error("not an address");
  return bytes;
}
export function encode(bytes) {
  let value = 0n, text = "";
  for (const byte of bytes) value = value * 256n + BigInt(byte);
  while (value) { text = ALPHABET[Number(value % 58n)] + text; value /= 58n; }
  for (const byte of bytes) { if (byte) break; text = "1" + text; }
  return text;
}
export function little(value, size) {
  let rest = BigInt(value);
  if (rest < 0n || rest >= 1n << BigInt(size * 8)) throw new Error("the number does not fit");
  return Uint8Array.from({length: size}, () => { const byte = Number(rest & 255n); rest >>= 8n; return byte; });
}
export function readLittle(bytes, at, size) {
  let value = 0n;
  for (let i = size - 1; i >= 0; i--) value = value * 256n + BigInt(bytes[at + i]);
  return value;
}
export function join(...parts) {
  const all = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let at = 0;
  for (const part of parts) { all.set(part, at); at += part.length; }
  return all;
}

function power(base, exponent) {
  let result = 1n;
  for (base %= P; exponent; exponent >>= 1n, base = base * base % P) if (exponent & 1n) result = result * base % P;
  return result;
}
const D = (P - 121665n) * power(121666n, P - 2n) % P;
// An address of a program must not be a point of the curve, or somebody could hold a key for it.
export function onCurve(bytes) {
  const y = readLittle(bytes, 0, 32) & (1n << 255n) - 1n;
  if (y >= P) return y - P < 19n ? onCurve(little(y - P, 32)) : false;
  const square = y * y % P, x2 = (square - 1n + P) * power(D * square + 1n, P - 2n) % P;
  return x2 === 0n ? !(bytes[31] >> 7) : power(x2, (P - 1n) / 2n) === 1n;
}
export async function programAddress(seeds, program) {
  for (let bump = 255; bump >= 0; bump--) {
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", join(...seeds, Uint8Array.of(bump), decode(program), new TextEncoder().encode("ProgramDerivedAddress"))));
    if (!onCurve(hash)) return encode(hash);
  }
  throw new Error("no address");
}
export const walletAccount = (owner, mint) => programAddress([decode(owner), decode(TOKEN), decode(mint)], ASSOCIATED);

const read = key => ({key, signs: false, writes: false}), write = key => ({key, signs: false, writes: true}), sign = key => ({key, signs: true, writes: true});
export const limit = units => ({program: BUDGET, accounts: [], data: join(Uint8Array.of(2), little(units, 4))});
export const openAccount = (payer, mint, account) => ({program: ASSOCIATED, accounts: [sign(payer), write(account), read(payer), read(mint), read(SYSTEM), read(TOKEN)], data: Uint8Array.of(1)});
export const takeTestTokens = (pool, owner, mint, account) => ({program: pool.program, accounts: [sign(owner), write(mint), write(account), read(pool.test_authority), read(TOKEN)], data: Uint8Array.of(4)});
export const swap = (pool, owner, mine, amount, least, xToY) => {
  const x = [pool.vault_x, mine.x], y = [pool.vault_y, mine.y], [from, to] = xToY ? [x, y] : [y, x];
  return {program: pool.program, accounts: [sign(owner), write(pool.pool), write(from[0]), write(to[0]), write(from[1]), write(to[1]), read(TOKEN)], data: join(Uint8Array.of(3), little(amount, 8), little(least, 8))};
};
const both = tag => (pool, owner, mine, ...numbers) => ({program: pool.program, accounts: [sign(owner), ...[pool.pool, pool.vault_x, pool.vault_y, pool.shares, mine.x, mine.y, mine.shares].map(write), read(TOKEN)], data: join(Uint8Array.of(tag), ...numbers.map(number => little(number, 8)))});
export const add = both(1), remove = both(2);

export const sameBytes = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);

/** Wallet Standard must advertise Devnet for both the wallet and this account. */
export function devnetAccount(wallet, account) {
  if (!wallet?.chains?.includes("solana:devnet") || !account?.chains?.includes("solana:devnet")
      || !account?.features?.includes("solana:signTransaction")
      || !(account.publicKey instanceof Uint8Array) || account.publicKey.length !== 32
      || !sameBytes(decode(account.address), account.publicKey)) throw new Error("Use a wallet account that supports Devnet.");
  const versions = wallet.features?.["solana:signTransaction"]?.supportedTransactionVersions;
  if (!versions?.includes("legacy")) throw new Error("This wallet cannot sign the legacy transaction.");
  return account;
}

/** Do not send a wallet-returned message other than the exact simulated one. */
export async function verifiedSignedTransaction(unsigned, returned, payer) {
  if (!(returned instanceof Uint8Array) || unsigned[0] !== 1 || returned[0] !== 1
      || unsigned.length < 66 || returned.length !== unsigned.length
      || !sameBytes(returned.subarray(65), unsigned.subarray(65))) {
    throw new Error("The wallet returned a different transaction. Nothing was sent.");
  }
  const key = await crypto.subtle.importKey("raw", decode(payer), "Ed25519", false, ["verify"]);
  const signature = returned.slice(1, 65), message = returned.slice(65);
  if (!await crypto.subtle.verify("Ed25519", key, signature, message))
    throw new Error("The wallet signature did not match the selected account. Nothing was sent.");
  return returned.slice();
}

/** A transaction with one empty signature, for the wallet to fill in. */
export function transaction(payer, instructions, blockhash) {
  const found = new Map([[payer, {key: payer, signs: true, writes: true}]]);
  const see = meta => { const old = found.get(meta.key); if (old) { old.signs ||= meta.signs; old.writes ||= meta.writes; } else found.set(meta.key, {...meta}); };
  for (const one of instructions) { one.accounts.forEach(see); see(read(one.program)); }
  const rank = meta => (meta.signs ? 0 : 2) + (meta.writes ? 0 : 1), metas = [...found.values()].sort((a, b) => (b.key === payer) - (a.key === payer) || rank(a) - rank(b));
  if (metas.filter(meta => meta.signs).length !== 1 || metas.length > 100) throw new Error("only one signer");
  const at = key => metas.findIndex(meta => meta.key === key), quiet = signs => metas.filter(meta => meta.signs === signs && !meta.writes).length;
  const size = n => n < 128 ? Uint8Array.of(n) : Uint8Array.of(n & 127 | 128, n >> 7);
  const message = join(Uint8Array.of(1, quiet(true), quiet(false)), size(metas.length), ...metas.map(meta => decode(meta.key)), decode(blockhash), size(instructions.length),
    ...instructions.flatMap(one => [Uint8Array.of(at(one.program)), size(one.accounts.length), Uint8Array.from(one.accounts, meta => at(meta.key)), size(one.data.length), one.data]));
  return join(Uint8Array.of(1), new Uint8Array(64), message);
}

// The same numbers as program/src/math.rs. null means that the program would refuse.
const fits = (...sums) => sums.every(sum => sum < 1n << 64n), up = (a, b, d) => (a * b + d - 1n) / d;
export function quoteSwap(amount, reserveIn, reserveOut) {
  const net = amount - amount * 3n / 1000n;
  if (amount <= 0n || !reserveIn) return null;
  const out = net * reserveOut / (reserveIn + net);
  return out > 0n && out < reserveOut && fits(reserveIn + amount) ? {out, fee: amount - net, impact: Number((net * reserveOut - out * reserveIn) * 1_000_000n / (net * reserveOut)) / 10_000} : null;
}
export function quoteAdd(maxX, maxY, {x, y, supply}) {
  if (!x || !y) return null;
  const all = supply + LOCKED, a = maxX * all / x, b = maxY * all / y, shares = a < b ? a : b;
  const dx = up(shares, x, all), dy = up(shares, y, all);
  return shares > 0n && fits(x + dx, y + dy, all + shares) ? {x: dx, y: dy, shares} : null;
}
export function quoteRemove(shares, {x, y, supply}) {
  const all = supply + LOCKED, out = {x: shares * x / all, y: shares * y / all};
  return shares > 0n && shares <= supply && out.x > 0n && out.y > 0n ? out : null;
}
export function readPool(bytes, pool) {
  if (bytes.length !== 192 || new TextDecoder().decode(bytes.subarray(0, 8)) !== "CRUSTP01") throw new Error("this is not a pool");
  [pool.x.mint, pool.y.mint, pool.vault_x, pool.vault_y, pool.shares].forEach((key, i) => { if (encode(bytes.subarray(16 + 32 * i, 48 + 32 * i)) !== key) throw new Error("this is another pool"); });
  return {x: readLittle(bytes, 176, 8), y: readLittle(bytes, 184, 8)};
}
export function parse(text, decimals) {
  const clean = text.trim().replace(",", "."), match = /^(\d{0,20})(?:\.(\d*))?$/.exec(clean);
  if (!match || !(match[1] || match[2]) || (match[2] || "").length > decimals) return null;
  const value = BigInt((match[1] || "0") + (match[2] || "").padEnd(decimals, "0"));
  return value < 1n << 64n ? value : null;
}
export function show(value, decimals, places = decimals) {
  const text = value.toString().padStart(decimals + 1, "0"), whole = BigInt(text.slice(0, -decimals)).toLocaleString("en-US"), rest = text.slice(-decimals).slice(0, places).replace(/0+$/, "");
  return rest ? `${whole}.${rest}` : whole;
}
