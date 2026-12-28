/** A client from `crust client-gen --sdk` runs the SDK's own code. `npm run check` checks its types. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { App, address } from "../src/index.ts";
import { payOnceApp, payOnceIdl } from "../examples/clients/pay_once.ts";

const key = (n: number) => address(new Uint8Array(32).fill(n));
const program = key(9), fund = key(1), owner = key(2), to = key(3), invoice = key(4);

test("a typed client makes what the plain App makes", async () => {
  const typed = payOnceApp(program), plain = new App(payOnceIdl, program);
  const accounts = { fund, owner, to }, args = { invoice, amount: 5n };
  assert.deepEqual(await typed.instruction("pay", accounts, args), await plain.instruction("pay", accounts, args));
  assert.deepEqual(typed.create("Fund", fund, owner), plain.create("Fund", fund, owner));
  assert.equal((await typed.instruction("open", { fund, owner })).data.length, 8);
  const paid: bigint = typed.decode("Fund", typed.encodeAccount("Fund", { owner, paid: 7n })).paid;
  assert.equal(paid, 7n);
});

test("the mark of an invoice depends on the fund and the invoice, and cannot be replaced", async () => {
  const app = payOnceApp(program);
  const mark = async (fund: string, invoice: string) => (await app.instruction("pay", { fund, owner, to }, { invoice, amount: 5n })).accounts[3]!.address;
  assert.equal(new Set([await mark(fund, invoice), await mark(fund, key(5)), await mark(key(6), invoice)]).size, 3);
  await assert.rejects(app.instruction("pay", { fund, owner, to, invoice_mark: owner }, { invoice, amount: 5n }), /invoice_mark must be/);
});

test("mistakes are type errors, and still refused at run time", async () => {
  const app = payOnceApp(program);
  // @ts-expect-error a wrong instruction name
  await assert.rejects(app.instruction("payy", { fund, owner, to }, { invoice, amount: 5n }), /unknown instruction/);
  // @ts-expect-error a missing account
  await assert.rejects(app.instruction("pay", { fund, owner }, { invoice, amount: 5n }), /missing account to/);
  // @ts-expect-error missing values
  await assert.rejects(app.instruction("pay", { fund, owner, to }), /missing value invoice/);
  // @ts-expect-error a number where a bigint belongs
  await assert.rejects(app.instruction("deposit", { fund, from: owner }, { amount: 5 }), /bigint from 0/);
  // @ts-expect-error a wrong account type
  assert.throws(() => app.space("Fundd"), /unknown account type/);
});
