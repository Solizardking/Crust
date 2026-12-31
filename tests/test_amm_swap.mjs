import test from "node:test";
import assert from "node:assert/strict";
import * as chain from "../site/amm-chain.js";
import {
  DEVNET,
  DEVNET_CHAIN,
  hasDevnetChain,
  isUsableWallet,
  assertDevnet,
  parseTransaction,
  verifySignedTransaction,
  executeSwapTransaction,
} from "../site/amm-swap.js";

const MAINNET_GENESIS = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d";
const BLOCKHASH_1 = chain.encode(new Uint8Array(32).fill(11));
const BLOCKHASH_2 = chain.encode(new Uint8Array(32).fill(22));
const PROG_A = chain.encode(new Uint8Array(32).fill(33));
const ACCT_A = chain.encode(new Uint8Array(32).fill(44));
const ACCT_B = chain.encode(new Uint8Array(32).fill(55));

async function makeEd25519Identity() {
  const kp = await crypto.subtle.generateKey({name: "Ed25519"}, true, ["sign", "verify"]);
  const rawPub = new Uint8Array(await crypto.subtle.exportKey("raw", kp.publicKey));
  return {kp, rawPub, address: chain.encode(rawPub)};
}

async function signLegacyTx(unsignedTx, privateKey) {
  const parsed = parseTransaction(unsignedTx);
  const sig = new Uint8Array(await crypto.subtle.sign({name: "Ed25519"}, privateKey, parsed.message));
  const out = new Uint8Array(unsignedTx.length);
  out.set(unsignedTx);
  out.set(sig, 1);
  return out;
}

function sampleInstructions(payerAddress) {
  return [{
    program: PROG_A,
    accounts: [
      {key: payerAddress, signs: true, writes: true},
      {key: ACCT_A, signs: false, writes: true},
      {key: ACCT_B, signs: false, writes: false},
    ],
    data: Uint8Array.of(1, 2, 3, 4),
  }];
}

function makeMockRpc({genesis = DEVNET, genesisSeq = null, blockhash = BLOCKHASH_1, simErr = null} = {}) {
  const calls = [];
  let genesisIdx = 0;
  const rpc = async (method, ...params) => {
    calls.push({method, params});
    if (method === "getGenesisHash") {
      if (genesisSeq) return genesisSeq[Math.min(genesisIdx++, genesisSeq.length - 1)];
      return genesis;
    }
    if (method === "getLatestBlockhash") return {value: {blockhash}};
    if (method === "simulateTransaction") return {value: {err: simErr}};
    if (method === "sendTransaction") return "5MockSig111111111111111111111111111111111111";
    throw new Error("unexpected rpc method: " + method);
  };
  return {rpc, calls};
}

function makeWallet({chains = [DEVNET_CHAIN], signFn}) {
  return {
    name: "MockWallet",
    chains,
    features: {
      "standard:connect": {connect: async () => ({accounts: []})},
      "solana:signTransaction": {signTransaction: signFn},
    },
  };
}

test("network: rejects wrong chain on wallet or account (requires solana:devnet)", async () => {
  const user = await makeEd25519Identity();
  const mainnetOnlyWallet = makeWallet({chains: ["solana:mainnet"], signFn: async () => []});
  assert.equal(hasDevnetChain(["solana:mainnet"]), false);
  assert.equal(hasDevnetChain([DEVNET_CHAIN]), true);
  assert.equal(isUsableWallet(mainnetOnlyWallet), false);

  const devnetWallet = makeWallet({chains: [DEVNET_CHAIN], signFn: async () => []});
  assert.equal(isUsableWallet(devnetWallet), true);

  const {rpc, calls} = makeMockRpc();
  await assert.rejects(
    () => executeSwapTransaction({
      pool: {genesis: DEVNET},
      wallet: mainnetOnlyWallet,
      account: {address: user.address, chains: [DEVNET_CHAIN]},
      instructions: sampleInstructions(user.address),
      rpc,
    }),
    /solana:devnet/i,
  );
  assert.equal(calls.length, 0, "must refuse before any RPC call");

  await assert.rejects(
    () => executeSwapTransaction({
      pool: {genesis: DEVNET},
      wallet: devnetWallet,
      account: {address: user.address, chains: ["solana:mainnet"]},
      instructions: sampleInstructions(user.address),
      rpc,
    }),
    /solana:devnet/i,
  );
  assert.equal(calls.length, 0, "must refuse before any RPC call");
});

test("network: rejects mainnet genesis in pool config, before simulate, and before send", async () => {
  const user = await makeEd25519Identity();
  const wallet = makeWallet({
    signFn: async ({transaction}) => [{signedTransaction: await signLegacyTx(transaction, user.kp.privateKey)}],
  });
  const account = {address: user.address, chains: [DEVNET_CHAIN]};

  // 1. pool.genesis is Mainnet
  {
    const {rpc, calls} = makeMockRpc({genesis: DEVNET});
    await assert.rejects(
      () => executeSwapTransaction({pool: {genesis: MAINNET_GENESIS}, wallet, account, instructions: sampleInstructions(user.address), rpc}),
      /genesis hash/i,
    );
    assert.equal(calls.length, 0);
  }

  // 2. RPC returns Mainnet genesis before simulate
  {
    const {rpc, calls} = makeMockRpc({genesis: MAINNET_GENESIS});
    await assert.rejects(
      () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account, instructions: sampleInstructions(user.address), rpc}),
      /genesis hash/i,
    );
    assert.deepEqual(calls.map(c => c.method), ["getGenesisHash"]);
  }

  // 3. RPC flips to Mainnet genesis between simulate and send
  {
    const {rpc, calls} = makeMockRpc({genesisSeq: [DEVNET, MAINNET_GENESIS]});
    await assert.rejects(
      () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account, instructions: sampleInstructions(user.address), rpc}),
      /genesis hash/i,
    );
    assert.deepEqual(calls.map(c => c.method), ["getGenesisHash", "getLatestBlockhash", "simulateTransaction", "getGenesisHash"]);
    assert.equal(calls.some(c => c.method === "sendTransaction"), false, "must never call sendTransaction on wrong genesis");
  }
});

test("simulate-then-sign binding: rejects wallet changing blockhash", async () => {
  const user = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);
  const {rpc, calls} = makeMockRpc();
  const wallet = makeWallet({
    signFn: async () => {
      const altered = chain.transaction(user.address, [chain.limit(250_000), ...ix], BLOCKHASH_2);
      return [{signedTransaction: await signLegacyTx(altered, user.kp.privateKey)}];
    },
  });

  await assert.rejects(
    () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
    /does not match the simulated transaction/i,
  );
  assert.equal(calls.some(c => c.method === "sendTransaction"), false);
});

test("simulate-then-sign binding: rejects wallet changing fee payer", async () => {
  const user = await makeEd25519Identity();
  const attacker = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);
  const {rpc, calls} = makeMockRpc();
  const wallet = makeWallet({
    signFn: async () => {
      const alteredIx = sampleInstructions(attacker.address);
      const altered = chain.transaction(attacker.address, [chain.limit(250_000), ...alteredIx], BLOCKHASH_1);
      return [{signedTransaction: await signLegacyTx(altered, attacker.kp.privateKey)}];
    },
  });

  await assert.rejects(
    () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
    /does not match the simulated transaction/i,
  );
  assert.equal(calls.some(c => c.method === "sendTransaction"), false);
});

test("simulate-then-sign binding: rejects wallet adding an instruction", async () => {
  const user = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);
  const {rpc, calls} = makeMockRpc();
  const wallet = makeWallet({
    signFn: async () => {
      const extraIx = {program: PROG_A, accounts: [{key: user.address, signs: true, writes: true}], data: Uint8Array.of(9, 9)};
      const altered = chain.transaction(user.address, [chain.limit(250_000), ...ix, extraIx], BLOCKHASH_1);
      return [{signedTransaction: await signLegacyTx(altered, user.kp.privateKey)}];
    },
  });

  await assert.rejects(
    () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
    /does not match the simulated transaction/i,
  );
  assert.equal(calls.some(c => c.method === "sendTransaction"), false);
});

test("simulate-then-sign binding: rejects wallet reordering accounts", async () => {
  const user = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);
  const {rpc, calls} = makeMockRpc();
  const wallet = makeWallet({
    signFn: async ({transaction}) => {
      // Swap two 32-byte account keys (index 1 and index 2) inside the message and sign the mutated message.
      const mutated = new Uint8Array(transaction);
      const parsed = parseTransaction(mutated);
      // Account keys start at msgStart + 3 (header) + 1 (compact-u16 count < 128) = 65 + 4 = 69.
      const k1Start = 69 + 32;
      const k2Start = 69 + 64;
      const tmp = mutated.slice(k1Start, k1Start + 32);
      mutated.set(mutated.slice(k2Start, k2Start + 32), k1Start);
      mutated.set(tmp, k2Start);
      assert.equal(parsed.sigCount, 1);
      return [{signedTransaction: await signLegacyTx(mutated, user.kp.privateKey)}];
    },
  });

  await assert.rejects(
    () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
    /does not match the simulated transaction/i,
  );
  assert.equal(calls.some(c => c.method === "sendTransaction"), false);
});

test("simulate-then-sign binding: rejects missing or invalid fee-payer signature", async () => {
  const user = await makeEd25519Identity();
  const other = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);

  // 1. All-zero signature
  {
    const {rpc, calls} = makeMockRpc();
    const wallet = makeWallet({signFn: async ({transaction}) => [{signedTransaction: new Uint8Array(transaction)}]});
    await assert.rejects(
      () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
      /missing a fee-payer signature/i,
    );
    assert.equal(calls.some(c => c.method === "sendTransaction"), false);
  }

  // 2. Signature produced by wrong key
  {
    const {rpc, calls} = makeMockRpc();
    const wallet = makeWallet({
      signFn: async ({transaction}) => [{signedTransaction: await signLegacyTx(transaction, other.kp.privateKey)}],
    });
    await assert.rejects(
      () => executeSwapTransaction({pool: {genesis: DEVNET}, wallet, account: {address: user.address, chains: [DEVNET_CHAIN]}, instructions: ix, rpc}),
      /invalid fee-payer signature/i,
    );
    assert.equal(calls.some(c => c.method === "sendTransaction"), false);
  }
});

test("happy path: verifies Devnet before simulate and before send, binds exact message bytes, and sends once", async () => {
  const user = await makeEd25519Identity();
  const ix = sampleInstructions(user.address);
  const {rpc, calls} = makeMockRpc({genesis: DEVNET});
  const stages = [];
  let signedBytes = null;

  const wallet = makeWallet({
    chains: [DEVNET_CHAIN],
    signFn: async ({account, transaction, chain: ch}) => {
      assert.equal(ch, DEVNET_CHAIN);
      assert.equal(account.address, user.address);
      signedBytes = await signLegacyTx(transaction, user.kp.privateKey);
      return [{signedTransaction: signedBytes}];
    },
  });

  const out = await executeSwapTransaction({
    pool: {genesis: DEVNET},
    wallet,
    account: {address: user.address, chains: [DEVNET_CHAIN]},
    instructions: ix,
    rpc,
    onStage: s => stages.push(s),
  });

  assert.equal(out.signature, "5MockSig111111111111111111111111111111111111");
  assert.deepEqual(stages, ["sign", "send"]);
  assert.deepEqual(calls.map(c => c.method), [
    "getGenesisHash",
    "getLatestBlockhash",
    "simulateTransaction",
    "getGenesisHash",
    "sendTransaction",
  ]);
  const simB64 = calls.find(c => c.method === "simulateTransaction").params[0];
  const sentB64 = calls.find(c => c.method === "sendTransaction").params[0];
  const simParsed = parseTransaction(Uint8Array.from(atob(simB64), ch => ch.charCodeAt(0)));
  const sentParsed = parseTransaction(Uint8Array.from(atob(sentB64), ch => ch.charCodeAt(0)));
  assert.deepEqual(sentParsed.message, simParsed.message);
  await verifySignedTransaction(out.made, signedBytes, user.address);
});
