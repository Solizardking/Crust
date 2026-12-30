import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {createPrivateKey, createPublicKey, sign, webcrypto} from "node:crypto";
if (!globalThis.crypto) globalThis.crypto = webcrypto;

const chain = await import("data:text/javascript;base64,"+readFileSync(new URL("../../site/amm-chain.js", import.meta.url)).toString("base64"));

const privateKey = createPrivateKey({key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"), Buffer.alloc(32, 11)]), format: "der", type: "pkcs8"});
const publicKey = new Uint8Array(createPublicKey(privateKey).export({format:"der",type:"spki"}).subarray(-32));
const payer = chain.encode(publicKey);
const wallet = {chains: ["solana:devnet"], features: {"solana:signTransaction":{supportedTransactionVersions:["legacy"]}}};
const account = {address:payer, publicKey, chains:["solana:devnet"], features:["solana:signTransaction"]};
const make = () => chain.transaction(payer,[chain.limit(250000)],chain.SYSTEM);

test("Devnet account identity is bound to public key and capabilities", () => {
  assert.equal(chain.devnetAccount(wallet, account),account);
  assert.throws(() => chain.devnetAccount({...wallet,chains:["solana:mainnet"]}, account));
  assert.throws(() => chain.devnetAccount(wallet,{...account,chains:["solana:mainnet"]}));
  assert.throws(() => chain.devnetAccount(wallet,{...account,publicKey:new Uint8Array(32)}));
  assert.throws(() => chain.devnetAccount(wallet,{...account,features:[]}));
  assert.throws(() => chain.devnetAccount({...wallet,features:{"solana:signTransaction":{supportedTransactionVersions:[0]}}},account));
});

test("wallet response is exact signed simulated message", async () => {
  const unsigned=make(), signed=unsigned.slice();
  signed.set(sign(null,Buffer.from(unsigned.subarray(65)),privateKey),1);
  const verified = await chain.verifiedSignedTransaction(unsigned,signed,payer);
  assert.deepEqual(verified,signed);
  assert.notEqual(verified,signed);
  const changed=signed.slice(); changed[changed.length-1]^=1;
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,changed,payer), /different transaction/);
  const bad=signed.slice(); bad[1]^=1;
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,bad,payer),/signature/);
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,signed,chain.SYSTEM),/signature/);
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,signed.subarray(0,-1),payer),/different transaction/);
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,signed.buffer,payer),/different transaction/);
  const extra=chain.join(signed,Uint8Array.of(0));
  await assert.rejects(chain.verifiedSignedTransaction(unsigned,extra,payer),/different transaction/);
});
