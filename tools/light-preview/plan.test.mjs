import test from 'node:test';
import assert from 'node:assert/strict';
import { plan } from './plan.mjs';

const rows = Array.from({length: 6}, (_, i) => ({
  owner: '1'.repeat(31) + (i + 2), amountBaseUnits: '100',
}));
const fixture = {network: 'devnet', decimals: 6, authority: '1'.repeat(31) + '9',
  maxSupplyBaseUnits: '1000', recipients: rows};

test('deterministic plan, sums, and batching', () => {
  const p = plan(fixture);
  assert.deepEqual(plan(fixture), p);
  assert.deepEqual(p.batches.map(b => b.totalBaseUnits), ['500', '100']);
  assert.equal(p.remainingBaseUnits, '400');
  assert.equal(p.broadcast, false);
  assert.equal(p.transactionBuilt, false);
});
test('rejects mainnet and duplicates', () => {
  assert.throws(() => plan({...fixture, network: 'mainnet'}), /Only devnet/);
  assert.throws(() => plan({...fixture, recipients: [rows[0], rows[0]]}), /Duplicate/);
});
test('rejects bad addresses, numeric and unsafe amounts', () => {
  for (const a of [1, '0', '01', '-2', '18446744073709551616'])
    assert.throws(() => plan({...fixture, recipients: [{...rows[0], amountBaseUnits: a}]}), /u64/);
  assert.throws(() => plan({...fixture, authority: '1'.repeat(32)}), /nonzero/);
  assert.throws(() => plan({...fixture, maxSupplyBaseUnits: '599'}), /supply cap/);
});
