// Compare the generated TypeScript client to expected-vectors.json,
// including the boundary cases (u64 0 / 2^64-1 / above 2^53, u8 0 / 255).
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";

import { ABI, decodeCustomError, transferInstruction } from "../../clients/ts/client.ts";

const root = join(dirname(process.argv[1]), "../..");
const vectors = JSON.parse(readFileSync(join(root, "expected-vectors.json"), "utf8"));
const idl = JSON.parse(readFileSync(join(root, "idl.anchor.json"), "utf8"));

function fail(message: string): never {
  throw new Error(message);
}
function hex(bytes: Uint8Array): string {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

if (vectors.program !== "transfer" || vectors.instructionCount !== 1) fail("program");
if (vectors.nativeWire.instructionDiscriminator !== false) fail("discriminator on wire");
const spec = vectors.instructions[0];
const pairs = [[true, true], [true, false], [false, true], [false, false]];
const names = ['payer', 'operator', 'ledger', 'asset'].map(String);
spec.accounts.forEach((account: any, i: number) => {
  if (account.name !== names[i] || account.index !== i) fail(`account ${i} name/index`);
  if (account.is_signer !== pairs[i][0] || account.is_writable !== pairs[i][1]) {
    fail(`account ${i} flags`);
  }
});

for (const testCase of vectors.cases) {
  const built = transferInstruction(vectors.programId.address,
    { payer: spec.accounts[0].address, operator: spec.accounts[1].address, ledger: spec.accounts[2].address, asset: spec.accounts[3].address },
    { quantity: BigInt(testCase.inputs.quantity),
       nonce: testCase.inputs.nonce,
       recipient: Uint8Array.from(testCase.inputs.recipient.bytes) });
  if (built.programId !== vectors.programId.address) fail("program id");
  if (hex(built.data) !== testCase.wire.hex) {
    fail(`${testCase.name} wire ${hex(built.data)} != ${testCase.wire.hex}`);
  }
  if (built.data.length !== testCase.wire.length) fail(`${testCase.name} wire length`);
  built.accounts.forEach((meta: any, i: number) => {
    const account = spec.accounts[i];
    if (meta.address !== account.address) fail(`account ${i} address`);
    if (meta.isSigner !== account.is_signer || meta.isWritable !== account.is_writable) {
      fail(`account ${i} meta flags`);
    }
  });
}

const disc = Uint8Array.from(spec.wire.discriminator.bytes);
if (spec.wire.discriminator.onWire !== false ||
    spec.wire.discriminator.preimage !== "global:transfer") fail("discriminator metadata");
if (hex(Uint8Array.from(idl.instructions[0].discriminator)) !== hex(disc)) fail("idl discriminator");
if (idl.rootbit.instructionDiscriminator !== false) fail("idl discriminator flag");

for (const row of vectors.errors) {
  if (decodeCustomError(row.code) !== row.name) fail(`error ${row.code}`);
}
if (decodeCustomError(0) !== undefined || decodeCustomError(6000) !== undefined) {
  fail("error decoder offset");
}
const same = (table: any[], label: string) => {
  if (table.length !== vectors.errors.length) fail(`${label} error count`);
  table.forEach((row, i) => {
    const e = vectors.errors[i];
    if (row.code !== e.code || row.name !== e.name || row.msg !== e.msg) fail(`${label} error ${i}`);
  });
};
same(idl.errors, "idl");
same([...ABI.errors], "manifest");

console.log("rootbit-abi-1 v3-abi10 transfer vectors match");
