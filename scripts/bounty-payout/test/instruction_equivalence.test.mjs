// Offline equivalence test: new helpers vs ORIGINAL spl-token 0.4.15 oracle output (before.json).
// Builds and serializes UNSIGNED transactions only. Never signs, never touches a network.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import { getAssociatedTokenAddressSync, createAssociatedTokenAccountIdempotentInstruction, createTransferCheckedInstruction, USDC_DECIMALS, MAINNET_USDC_MINT } from "../../bounty_payout.mjs";

const require = createRequire(new URL("../package.json", import.meta.url));
const web3 = require("@solana/web3.js");
const { PublicKey, SystemProgram, Transaction } = web3;
const before = JSON.parse(fs.readFileSync(process.env.BEFORE_JSON || new URL("./fixtures/payout-instructions-before.json", import.meta.url), "utf8"));

const seed = (n) => Uint8Array.from({ length: 32 }, (_, i) => (i * 7 + n) & 0xff);
const payer = web3.Keypair.fromSeed(seed(1)), recipient = web3.Keypair.fromSeed(seed(2)), other = web3.Keypair.fromSeed(seed(3));
const USDC = new PublicKey(MAINNET_USDC_MINT);
const desc = (ix) => ({ program: ix.programId.toBase58(), keys: ix.keys.map((k) => ({ pubkey: k.pubkey.toBase58(), signer: k.isSigner, writable: k.isWritable })), data_hex: Buffer.from(ix.data).toString("hex") });
const ser = (ixs, feePayer) => {
  const tx = new Transaction();
  ixs.forEach((ix) => tx.add(ix));
  tx.feePayer = feePayer;
  tx.recentBlockhash = "EETubP5AKHgjPAhzPAFcb8BAY1hMH639CWCFTqi3hq1k";
  return Buffer.from(tx.serialize({ requireAllSignatures: false, verifySignatures: false })).toString("hex");
};

test("fixture keys are the fixed fake keys", () => {
  assert.equal(payer.publicKey.toBase58(), before.keys.payer);
  assert.equal(recipient.publicKey.toBase58(), before.keys.recipient);
  assert.equal(other.publicKey.toBase58(), before.keys.other);
  assert.equal(USDC_DECIMALS, 6);
});

test("SOL transfer instruction and unsigned transaction bytes unchanged", () => {
  const cases = before.cases.filter((c) => c.kind === "sol");
  assert.ok(cases.length >= 4);
  for (const c of cases) {
    const ix = SystemProgram.transfer({ fromPubkey: payer.publicKey, toPubkey: recipient.publicKey, lamports: BigInt(c.lamports) });
    assert.deepEqual(desc(ix), c.ix);
    assert.equal(ser([ix], payer.publicKey), c.tx_hex);
  }
});

test("associated token addresses unchanged", () => {
  const cases = before.cases.filter((c) => c.kind === "ata");
  assert.ok(cases.length >= 6);
  for (const c of cases) {
    assert.equal(getAssociatedTokenAddressSync(new PublicKey(c.mint), new PublicKey(c.owner)).toBase58(), c.ata);
  }
});

test("USDC instructions and unsigned transaction bytes unchanged (with and without ATA creation)", () => {
  const cases = before.cases.filter((c) => c.kind === "usdc");
  assert.ok(cases.length >= 6);
  for (const c of cases) {
    const rAta = getAssociatedTokenAddressSync(USDC, recipient.publicKey);
    const pAta = getAssociatedTokenAddressSync(USDC, payer.publicKey);
    const ixs = [];
    if (c.ataMissing) ixs.push(createAssociatedTokenAccountIdempotentInstruction(payer.publicKey, rAta, recipient.publicKey, USDC));
    ixs.push(createTransferCheckedInstruction(pAta, USDC, rAta, payer.publicKey, BigInt(c.units), USDC_DECIMALS));
    assert.deepEqual(ixs.map(desc), c.ixs);
    assert.equal(ser(ixs, payer.publicKey), c.tx_hex);
  }
});

test("bigint-buffer and @solana/spl-token are no longer installed", () => {
  for (const name of ["bigint-buffer", "@solana/spl-token", "@solana/buffer-layout-utils"]) {
    assert.throws(() => require.resolve(name), "expected " + name + " to be absent");
  }
});
