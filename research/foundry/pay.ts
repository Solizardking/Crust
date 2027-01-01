/** The TypeScript SDK's answer to the same question as in workbench.py. Reads JSON {idl, program, calls} and prints each instruction.  node pay.ts < asked.json */
import { App } from "../../sdk/typescript/src/index.ts";

let text = "";
for await (const part of process.stdin) text += part;
const { idl, program, calls } = JSON.parse(text);
const app = new App(idl, program);
const out = [];
for (const { accounts, args } of calls) {
  const made = await app.instruction("pay", accounts, { ...args, amount: BigInt(args.amount) });
  out.push([made.programId, made.accounts.map((a: any) => [a.address, a.signer, a.writable]), Buffer.from(made.data).toString("hex")]);
}
console.log(JSON.stringify(out));
