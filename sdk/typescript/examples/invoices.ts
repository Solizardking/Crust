/** Invoices: pay each one once, with a client generated for this program.  node examples/invoices.ts */
import { example, show, test } from "./shared.ts";
import { payOnceApp } from "./clients/pay_once.ts";     // written by: crust client-gen <idl> --sdk

await example("pay_once");
const app = payOnceApp(await test("pay_once"));
const fund = await test("fund"), owner = await test("owner"), supplier = await test("supplier"), invoice = await test("invoice 1");

show("open", app.create("Fund", fund, owner), await app.instruction("open", { fund, owner }),
  await app.instruction("deposit", { fund, from: owner }, { amount: 5_000_000_000n }));
// The SDK adds the account that marks this invoice as paid, so paying it again is refused.
show("pay", await app.instruction("pay", { fund, owner, to: supplier }, { invoice, amount: 1_000_000_000n }));

const { paid } = app.decode("Fund", app.encodeAccount("Fund", { owner, paid: 1_000_000_000n }));
console.log(`\n${Number(paid) / 1e9} SOL paid so far`);
