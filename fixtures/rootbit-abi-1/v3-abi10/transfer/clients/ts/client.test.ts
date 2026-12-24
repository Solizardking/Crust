// Runtime check for the generated TypeScript client.
import { transferInstruction } from "./client.ts";

const ix = transferInstruction("prog", { payer: "11111111111111111111111111111111", operator: "11111111111111111111111111111111", ledger: "11111111111111111111111111111111", asset: "11111111111111111111111111111111" }, { quantity: 0n, nonce: 0, recipient: new Uint8Array(32) });
if (ix.data.length !== 41) {
  throw new Error("instruction length");
}
const view = new DataView(ix.data.buffer, ix.data.byteOffset, ix.data.byteLength);
if (view.getBigUint64(0, true) !== 0n) {
  throw new Error("packed input mismatch");
}
console.log("transfer Transfer client ok");
