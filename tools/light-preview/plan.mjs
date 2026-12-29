import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const U64 = (1n << 64n) - 1n;
const alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
const MAX_RECIPIENTS = 250, BATCH = 5;
function address(v) {
  if (typeof v !== 'string' || !/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(v))
    throw Error('Expected a base58 Solana public key');
  let n = 0n;
  for (const c of v) n = 58n * n + BigInt(alphabet.indexOf(c));
  let bytes = 0;
  for (let x = n; x; x >>= 8n) bytes++;
  if (bytes + (v.match(/^1*/)[0].length) !== 32 || n === 0n)
    throw Error('Expected a nonzero 32-byte Solana public key');
  return v;
}

function amount(x) {
  if (typeof x !== 'string' || !/^[1-9][0-9]{0,19}$/.test(x) || BigInt(x) > U64)
    throw Error('Amounts must be positive u64 decimal strings in base units');
  return BigInt(x);
}

export function plan(input) {
  if (!input || input.network !== 'devnet') throw Error('Only devnet plans are supported');
  if (!Number.isInteger(input.decimals) || input.decimals < 0 || input.decimals > 9)
    throw Error('Decimals must be 0 through 9');
  if (!Array.isArray(input.recipients) || input.recipients.length === 0 ||
      input.recipients.length > MAX_RECIPIENTS) throw Error('Use 1–250 recipients');
  const authority = address(input.authority);
  const budget = amount(input.maxSupplyBaseUnits);
  const seen = new Set();
  let sum = 0n;
  const rows = input.recipients.map(item => {
    const wallet = address(item.owner);
    if (seen.has(wallet)) throw Error('Duplicate recipient: ' + wallet);
    seen.add(wallet);
    const value = amount(item.amountBaseUnits);
    sum += value;
    if (sum > budget) throw Error('Total exceeds supply cap');
    return { owner: wallet, amountBaseUnits: value.toString() };
  });
  const batches = [];
  for (let i = 0; i < rows.length; i += BATCH) {
    const recipients = rows.slice(i, i + BATCH);
    batches.push({ index: batches.length, recipients,
      totalBaseUnits: recipients.reduce((a, x) => a + BigInt(x.amountBaseUnits), 0n).toString() });
  }
  const result = {
    schema: 'crust/light-devnet-airdrop-plan/v1',
    network: 'devnet',
    status: 'plan-only',
    mint: { authority, decimals: input.decimals, maxSupplyBaseUnits: budget.toString() },
    itemCount: rows.length, totalBaseUnits: sum.toString(), batches,
    remainingBaseUnits: (budget - sum).toString(),
    transactionBuilt: false, signed: false, broadcast: false,
  };
  return { ...result, planSha256: createHash('sha256').update(JSON.stringify(result)).digest('hex') };
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  try {
    if (process.argv.length !== 3) throw Error('Usage: node plan.mjs <devnet-plan.json>');
    console.log(JSON.stringify(plan(JSON.parse(readFileSync(process.argv[2], 'utf8'))), null, 2));
  } catch (e) {
    console.error(e.message);
    process.exitCode = 2;
  }
}
