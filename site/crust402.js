"use strict";
// The payment rules of research/crust402, for the browser. A simulation: every name is made up, and nothing here can pay, sign or send.
// The same 400 runs as in the receipt must give the same 16,000 answers here (test_terminal.py).
const Crust402 = (() => {
  const U64 = 1n << 64n;
  const REASONS = ["done", "the payer did not agree", "the permission has expired", "the quote has expired", "another service than the one that was allowed", "another asset", "a quote for nothing",
    "another amount than the quote", "more than one payment may be", "this quote or this transfer was used before", "more than the permission has left", "the payer has too little",
    "a number that does not fit", "no receipt for exactly this quote", "already delivered"];
  const same = (a, b) => ["id", "service", "asset", "amount", "resource", "expires"].every(k => a[k] === b[k]);
  const start = (source, destination, remaining) => ({source, destination, remaining, nonce: 0n, receipts: [], delivered: []});

  // The number of the first reason against this payment, or 0. All numbers are BigInt.
  function why(p, s, r) {
    const q = r.quote;
    if (!r.agreed) return 1;
    if (p.expires <= r.now) return 2;
    if (q.expires <= r.now) return 3;
    if (q.service !== p.service || r.payTo !== q.service) return 4;
    if (q.asset !== p.asset || r.asset !== q.asset) return 5;
    if (q.amount === 0n) return 6;
    if (r.paid !== q.amount) return 7;
    if (p.most < r.paid) return 8;
    if (s.receipts.some(x => x.quote.id === q.id || x.transfer === r.transfer)) return 9;
    if (s.remaining < r.paid) return 10;
    if (s.source < r.paid) return 11;
    if (s.destination + r.paid >= U64 || s.nonce + 1n >= U64) return 12;
    return 0;
  }
  function pay(p, s, r) {
    const reason = why(p, s, r);
    if (reason === 0) {
      s.source -= r.paid; s.destination += r.paid; s.remaining -= r.paid; s.nonce += 1n;
      s.receipts.push({quote: r.quote, paid: r.paid, transfer: r.transfer, time: r.now});
    }
    return reason;
  }
  function deliver(s, quote) {
    const reason = !s.receipts.some(x => same(x.quote, quote)) ? 13 : s.delivered.some(x => same(x, quote)) ? 14 : 0;
    if (reason === 0) s.delivered.push(quote);
    return reason;
  }
  return {REASONS, start, why, pay, deliver};
})();
if (typeof module === "object") module.exports = Crust402;
