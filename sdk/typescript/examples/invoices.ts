/** Invoices: prove a fund that pays each invoice once, then make the transaction that pays one.  node examples/invoices.ts */
import { App } from "../src/index.ts";
import { example, show, test } from "./shared.ts";

const { idl } = await example("pay_once");
const app = new App(idl, await test("pay_once"));      // use your deployed program's address here
const fund = await test("fund"), owner = await test("owner"), to = await test("shop"), invoice = await test("invoice 1");

// The account that remembers this invoice is filled in. Its address comes from the fund and the invoice.
show("pay", await app.instruction("pay", { fund, owner, to }, { invoice, amount: 1_000_000_000n }));
console.log(`\nerror 5 means "${app.explain(5)}"`);
