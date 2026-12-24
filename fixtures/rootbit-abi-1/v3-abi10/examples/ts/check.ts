// Compare the generated TypeScript clients for rootbit-abi-1 ABI 1.0 to the
// pinned vectors and to u64 / u8 boundary inputs.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";

import {
  decodeCustomError as transferDecode,
  transferInstruction,
} from "../../transfer/clients/ts/client.ts";
import {
  decodeCustomError as vaultDecode,
  vaultInstruction,
} from "../../vault/clients/ts/client.ts";

const here = dirname(process.argv[1]);
const root = join(here, "../..");
const v2 = join(root, "../v2");

function fail(message: string): never {
  throw new Error(message);
}

function hex(bytes: Uint8Array): string {
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function bytesFrom(value: number[], what: string): Uint8Array {
  if (!Array.isArray(value) || value.some((byte) => !Number.isInteger(byte) || byte < 0 || byte > 255)) {
    fail(`${what} is not a byte array`);
  }
  return Uint8Array.from(value);
}

function sameHex(bytes: Uint8Array, expected: string, what: string): void {
  const got = hex(bytes);
  if (got !== expected) fail(`${what}: ${got} != ${expected}`);
}

function checkMetas(
  metas: { address: string; isSigner: boolean; isWritable: boolean }[],
  rows: { name: string; hex: string; is_signer: boolean; is_writable: boolean }[],
  label: string,
): void {
  if (metas.length !== rows.length) fail(`${label}: account count`);
  rows.forEach((row, index) => {
    const meta = metas[index];
    if (meta.address !== row.hex) fail(`${label}: account ${index} key`);
    if (meta.isSigner !== row.is_signer || meta.isWritable !== row.is_writable) {
      fail(`${label}: account ${index} flags`);
    }
  });
}

function checkErrors(
  decode: (code: number) => string | undefined,
  rows: { code: number; name: string }[],
  label: string,
): void {
  if (rows.length !== 3) fail(`${label}: expected 3 errors`);
  for (const row of rows) {
    if (decode(row.code) !== row.name) fail(`${label}: error ${row.code}`);
  }
  for (const reserved of [0, 15, 6000]) {
    if (decode(reserved) !== undefined) fail(`${label}: accepted code ${reserved}`);
  }
}

// Rootbit's published transfer vector.
const transferVectors = JSON.parse(readFileSync(join(root, "transfer/expected-vectors.json"), "utf8"));
if (transferVectors.program !== "transfer" || transferVectors.instructionCount !== 1) {
  fail("transfer fixture shape");
}
const transferSpec = transferVectors.instructions[0];
const quantity = BigInt(String(transferSpec.inputs.quantity));
const nonce = transferSpec.inputs.nonce;
const recipient = bytesFrom(transferSpec.inputs.recipient.bytes, "recipient");
sameHex(recipient, transferSpec.inputs.recipient.hex, "recipient");
const transferAccounts = {
  payer: transferSpec.accounts[0].hex,
  operator: transferSpec.accounts[1].hex,
  ledger: transferSpec.accounts[2].hex,
  asset: transferSpec.accounts[3].hex,
};
const transferIx = transferInstruction(
  transferVectors.programId.address,
  transferAccounts,
  { quantity, nonce, recipient },
);
if (transferIx.programId !== transferVectors.programId.address) fail("transfer program id");
sameHex(transferIx.data, transferSpec.wire.hex, "transfer wire");
checkMetas(transferIx.accounts, transferSpec.accounts, "transfer");
checkErrors(transferDecode, transferVectors.errors, "transfer");

// The v2 vault vectors, replayed through the v3-abi10 generated client.
const vaultVectors = JSON.parse(readFileSync(join(v2, "expected-vectors.json"), "utf8"));
if (vaultVectors.program !== "vault" || vaultVectors.instructionCount !== 1) {
  fail("vault fixture shape");
}
const vaultSpec = vaultVectors.instructions[0];
const amount = BigInt(String(vaultSpec.inputs.amount));
const bump = vaultSpec.inputs.bump;
const owner = bytesFrom(vaultSpec.inputs.owner.bytes, "owner");
sameHex(owner, vaultSpec.inputs.owner.hex, "owner");
const vaultAccounts = {
  authority: vaultSpec.accounts[0].hex,
  delegate: vaultSpec.accounts[1].hex,
  vault: vaultSpec.accounts[2].hex,
  mint: vaultSpec.accounts[3].hex,
};
const vaultIx = vaultInstruction(
  vaultVectors.programId.address,
  vaultAccounts,
  { amount, bump, owner },
);
if (vaultIx.programId !== vaultVectors.programId.address) fail("vault program id");
sameHex(vaultIx.data, vaultSpec.wire.hex, "vault wire");
checkMetas(vaultIx.accounts, vaultSpec.accounts, "vault");
checkErrors(vaultDecode, vaultVectors.errors, "vault");

// Boundary inputs. Decimal strings go through BigInt so values above 2^53 are
// never rounded by a JS Number conversion.
const boundaries: [string, string][] = [
  ["0", "0000000000000000"],
  ["1", "0100000000000000"],
  ["4294967296", "0000000001000000"],
  ["9007199254740991", "ffffffffffff1f00"],
  ["9007199254740992", "0000000000002000"],
  ["9007199254740993", "0100000000002000"],
  ["9223372036854775808", "0000000000000080"],
  ["18364758544493064720", "1032547698badcfe"],
  ["18446744073709551615", "ffffffffffffffff"],
];
const boundaryKey = Uint8Array.from({ length: 32 }, (_, index) => index);
const boundaryKeyHex = hex(boundaryKey);
for (const [decimal, leHex] of boundaries) {
  const q = BigInt(decimal);
  const a = BigInt(decimal);
  for (const byte of [0, 255]) {
    const tx = transferInstruction(
      "prog",
      { payer: "payer", operator: "operator", ledger: "ledger", asset: "asset" },
      { quantity: q, nonce: byte, recipient: boundaryKey },
    );
    sameHex(tx.data, `${leHex}${byte.toString(16).padStart(2, "0")}${boundaryKeyHex}`, `transfer boundary ${decimal}/${byte}`);
    const vx = vaultInstruction(
      "prog",
      { authority: "authority", delegate: "delegate", vault: "vault", mint: "mint" },
      { amount: a, bump: byte, owner: boundaryKey },
    );
    sameHex(vx.data, `${leHex}${byte.toString(16).padStart(2, "0")}${boundaryKeyHex}`, `vault boundary ${decimal}/${byte}`);
  }
}

console.log("rootbit-abi-1 v3-abi10 TypeScript transfer + vault vectors and boundaries match");
