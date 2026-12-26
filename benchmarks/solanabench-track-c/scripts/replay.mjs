// Original 0tx five-language SolanaBench v0.1.0 LiteSVM 1.6.4 replay harness.
// Clean-room implementation from Mycelium's public METHODOLOGY.md specification (no upstream code copied).
// Usage:
//   node scripts/replay.mjs --samples 10000 --arms root,rt,rs,crust,lean \
//     --base-dir .deps/mycelium --crust-dir .work/crust --lean-dir .work/lean/certify \
//     --out .work/out [--workload 0]
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync, openSync, writeSync, closeSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(resolve(ROOT, '.deps/node/package.json'));
const { LiteSVM, FailedTransactionMetadata } = req('litesvm');
const kit = req('@solana/kit');

// CLI argument parsing
const args = {};
for (let i = 2; i < process.argv.length; i += 2) {
  args[process.argv[i].replace(/^--/, '')] = process.argv[i + 1];
}
const SAMPLES = Number(args.samples ?? 10000);
assert(Number.isSafeInteger(SAMPLES) && SAMPLES >= 10 && SAMPLES <= 10000, 'samples must be 10..10000');
const ARMS = (args.arms ?? 'root,rt,rs,crust').split(',').filter(Boolean);
const suite = args.suite ?? 'matched';
assert(['oracle', 'matched'].includes(suite));
const ONLY = args.workload !== undefined && args.workload !== 'all' ? Number(args.workload) : null;
const BASE_DIR = resolve(args['base-dir'] ?? resolve(ROOT, '.deps/mycelium'));
const CRUST_DIR = args['crust-dir'] ? resolve(args['crust-dir']) : null;
const LEAN_DIR = args['lean-dir'] ? resolve(args['lean-dir']) : null;
const OUT_DIR = resolve(args.out ?? resolve(ROOT, '.work/replay'));
mkdirSync(OUT_DIR, { recursive: true });

const sha = b => createHash('sha256').update(b).digest('hex');

// Semantic BigInt oracle for all 48 workloads (exact integer arithmetic, floor division)
const ceilDiv = (a, b) => 1n + (a - 1n) / b;
const ORACLE = {
  sum: (x, y) => x + y, multiply: (x, y) => x * y, divide: (x, y) => x / y, remainder: (x, y) => x % y,
  distance: (x, y) => (x >= y ? x - y : y - x), ceil_div: (x, y) => ceilDiv(x, y),
  and_mask: (x, y) => x & y, or_mask: (x, y) => x | y, toggle: (x, y) => x ^ y,
  select_bits: (x, y, z) => (x & z) | (y & ~z), update_mask: (x, y, z, v) => (v & ~y) | (x & y),
  low12: x => x % 4096n, minimum: (x, y) => (x <= y ? x : y), maximum: (x, y) => (x >= y ? x : y),
  cap_sum: (x, y, z) => (z < x + y ? z : x + y), floor_sub: (x, y, z, v) => (x >= v ? 0n : v - x),
  above_limit: (x, y, z) => (z < x + y ? 1n : 0n), equal: (x, y) => (x === y ? 1n : 0n),
  amm_out: (x, y, z) => (x * y) / (x + z), fee_floor: (x, y) => (x * y) / 10000n,
  fee_ceil: (x, y) => ceilDiv(x * y, 10000n), after_fee: (x, y) => x - (x * y) / 10000n,
  impact_bps: (x, y) => (10000n * x) / (y + x), gross_up: (x, y) => ceilDiv(x * 10000n, y),
  share_floor: (x, y, z) => (x * y) / z, share_ceil: (x, y, z) => ceilDiv(x * y, z),
  vesting: (x, y, z) => (y < z ? (x * y) / z : x), residual: (x, y) => x % y,
  credit: (x, y, z, v) => x + v, interest: (x, y, z, v) => (v * (10000n + y)) / 10000n,
  mean3: (x, y, z) => (x + y + z) / 3n, weighted_mean: (x, y, z, v) => (x * y + v * z) / (y + z),
  norm2: (x, y, z) => x * x + y * y + z * z, moving_average: (x, y, z, v) => (x + 3n * v) / 4n,
  midpoint: (x, y) => (x + y) / 2n, squared_difference: (x, y) => (x - y) * (x - y),
  utilization: (x, y, z) => (10000n * x) / (z + y), healthy: (x, y, z) => (10000n * z <= x * y ? 1n : 0n),
  shortfall: (x, y, z, v) => (v >= x + y ? 0n : x + y - v), haircut: (x, y) => (x * (10000n - y)) / 10000n,
  coverage_bps: (x, y, z, v) => (10000n * v) / x, escrow: (x, y, z, v) => (v < x ? 0n : x),
  priority_fee: (x, y) => ceilDiv(x * y, 1000000n), cu_headroom: (x, y) => (x >= y ? 0n : y - x),
  fits_budget: (x, y, z) => (z >= x + y ? 1n : 0n), epoch_index: (x, y, z, v) => v / y,
  slot_in_epoch: (x, y, z, v) => v % y, padded_bytes: x => ((x - 1n) / 8n + 1n) * 8n,
};

// Deterministic corpus (seed 20261221): 10 hand-picked + 9,990 SHA-256 generated vectors
const SEED = 20261221;
const VECTORS = [
  [1, 1, 1, 0], [10000, 10000, 10000, 10000], [333, 30, 1, 1], [334, 30, 1, 0], [1000, 30, 1, 0],
  [1, 10000, 10000, 1], [10000, 1, 1, 9999], [4095, 4096, 4097, 0], [9999, 9999, 1, 10000], [1, 2, 3, 4],
];
while (VECTORS.length < SAMPLES) {
  const h = createHash('sha256').update(`${SEED}/${VECTORS.length}`).digest();
  VECTORS.push([
    1 + (h.readUInt32LE(0) % 10000),
    1 + (h.readUInt32LE(4) % 10000),
    1 + (h.readUInt32LE(8) % 10000),
    h.readUInt32LE(12) % 10001,
  ]);
}
const vectorHash = sha(JSON.stringify(VECTORS));
if (SAMPLES === 10000) {
  assert.equal(vectorHash, '779e21bd98b610939f002b5b1ceee0db81a9e57c8c226489d901f98aaa79208e', 'vectorHash mismatch');
}

const DOMAIN_BAD = [
  [0, 1, 1, 0], [1, 0, 1, 0], [1, 1, 0, 0], [10001, 1, 1, 0],
  [1, 10001, 1, 0], [1, 1, 10001, 0], [1, 1, 1, 10001], [2n ** 64n - 1n, 1, 1, 0],
];
const MALFORMED = ['short', 'missing', 'readonly', 'unsigned', 'wrongOwner', 'length'];

// Load manifests & published baseline CSV (for cross-check)
const baseBuild = JSON.parse(readFileSync(resolve(BASE_DIR, 'build.json')));
assert.deepEqual(Object.keys(ORACLE), baseBuild.ops.map(o => o.name));
const crustMap = CRUST_DIR ? new Map(JSON.parse(readFileSync(resolve(CRUST_DIR, 'crust-build.json'))).ops.map(o => [o.name, o])) : null;
const leanMap = LEAN_DIR ? new Map(JSON.parse(readFileSync(resolve(LEAN_DIR, 'lean-build.json'))).ops.map(o => [o.name, o])) : null;

const pubRaw = gunzipSync(readFileSync(resolve(BASE_DIR, 'anza-10000.csv.gz')));
assert.equal(sha(pubRaw), 'e6eb61a98c331be5e9d11793421cb6916db4299a898993a1e8727f46cf7d8069', 'published CSV sha256 mismatch');
const pubLines = pubRaw.toString().trimEnd().split('\n');

const addr = b => kit.getAddressCodec().decode(new Uint8Array(32).fill(b));
const PAYER = addr(81), STATE = addr(42), PROGRAM = addr(92), OTHER_OWNER = addr(93);
const CUSTOM_PREFIX = `Program ${PROGRAM} failed: custom program error: `;

function makeVm(elfBytes) {
  const vm = new LiteSVM().withSigverify(false).withTransactionHistory(0n);
  vm.airdrop(PAYER, kit.lamports(2000000000n));
  vm.addProgram(PROGRAM, elfBytes);
  resetAccount(vm, PROGRAM, 8);
  return vm;
}
function resetAccount(vm, owner, len) {
  vm.setAccount({
    address: STATE, programAddress: owner, executable: false,
    data: new Uint8Array(len).fill(255), lamports: kit.lamports(2000000n), space: BigInt(len),
  });
}
function buildTx(vm, vec, kind = 'valid') {
  const buf = Buffer.alloc(32);
  for (let i = 0; i < 4; i++) buf.writeBigUInt64LE(BigInt(vec[i]), i * 8);
  const role = kind === 'unsigned' ? kit.AccountRole.WRITABLE
    : kind === 'readonly' ? kit.AccountRole.READONLY_SIGNER
    : kit.AccountRole.WRITABLE_SIGNER;
  const ix = {
    programAddress: PROGRAM,
    accounts: kind === 'missing' ? [] : [{ address: STATE, role }],
    data: kind === 'short' ? buf.subarray(0, 24) : buf,
  };
  return kit.pipe(
    kit.createTransactionMessage({ version: 'legacy' }),
    m => kit.setTransactionMessageFeePayer(PAYER, m),
    m => kit.setTransactionMessageLifetimeUsingBlockhash({ blockhash: vm.latestBlockhash(), lastValidBlockHeight: 100n }, m),
    m => kit.appendTransactionMessageInstructions([ix], m),
    kit.compileTransaction,
  );
}
function classifyRefusal(res) {
  if (!(res instanceof FailedTransactionMetadata)) {
    return { kind: 'success', code: '', cu: Number(res.meta().computeUnitsConsumed()) };
  }
  const cu = Number(res.meta().computeUnitsConsumed());
  const line = res.meta().logs().find(l => l.includes(CUSTOM_PREFIX));
  if (line) {
    const code = String(Number(line.slice(line.indexOf(CUSTOM_PREFIX) + CUSTOM_PREFIX.length).trim()));
    return { kind: 'custom', code, cu };
  }
  return { kind: 'other', code: '', cu };
}

const tag = ONLY === null ? 'all' : `w${ONLY}`;
const obsPath = resolve(OUT_DIR, `${tag}-observations.csv`);
const refPath = resolve(OUT_DIR, `${tag}-refusals.csv`);
const obsFd = openSync(obsPath, 'w');
const refFd = openSync(refPath, 'w');
const colNames = { root: 'rootbit_cu', rt: 'rattlec_cu', rs: 'rust_cu', crust: 'crust_cu', lean: 'lean_cu' };
writeSync(obsFd, ['workload', 'case', 'x', 'y', 'z', 'v', 'expected', ...ARMS.map(a => colNames[a])].join(',') + '\n');
writeSync(refFd, 'workload,case,x,y,z,v,arm,kind,code,cu,error\n');

const indices = ONLY === null ? [...Array(48).keys()] : [ONLY];
const opResults = [];
let baselineDiffs = 0;

for (const opIdx of indices) {
  const op = baseBuild.ops[opIdx];
  const { name, group, builds } = op;
  if (ARMS.includes('lean') && !leanMap.has(name)) {
    assert(suite === 'oracle' && ['select_bits', 'update_mask'].includes(name), 'Missing Lean workload: ' + name);
    continue;
  }
  const vms = ARMS.map(a => {
    if (a === 'crust') {
      const m = crustMap.get(name);
      const b = readFileSync(resolve(CRUST_DIR, `${name}.so`));
      assert.equal(sha(b), m.sha256); assert.equal(b.length, m.bytes);
      return makeVm(b);
    }
    if (a === 'lean') {
      const m = leanMap.get(name);
      const b = readFileSync(resolve(LEAN_DIR, `${name}.so`));
      assert.equal(sha(b), m.sha256); assert.equal(b.length, m.bytes);
      return makeVm(b);
    }
    const b = readFileSync(resolve(BASE_DIR, 'elfs', name, `${a}.so`));
    assert.equal(sha(b), builds[a].sha256); assert.equal(b.length, builds[a].bytes);
    return makeVm(b);
  });

  // 1 warmup per VM on vectors[0], excluded from metrics
  for (const vm of vms) vm.simulateTransaction(buildTx(vm, VECTORS[0]));

  const sums = ARMS.map(() => 0);
  const validCount = ARMS.map(() => 0);
  const mismatches = ARMS.map(() => 0);
  const pubOffset = 1 + opIdx * 10014;

  for (let idx = 0; idx < SAMPLES; idx++) {
    const vec = VECTORS[idx];
    const expected = ORACLE[name](...vec.map(BigInt));
    const cu = new Array(ARMS.length);
    for (let j = 0; j < ARMS.length; j++) {
      const i = (j + idx) % ARMS.length;
      const r = vms[i].simulateTransaction(buildTx(vms[i], vec));
      cu[i] = Number(r.meta().computeUnitsConsumed());
      let ok = !(r instanceof FailedTransactionMetadata);
      if (ok) {
        const post = r.postAccounts().find(a => a.address === STATE);
        ok = Boolean(post && post.data.length === 8 && post.programAddress === PROGRAM
          && post.lamports === 2000000n && !post.executable
          && Buffer.from(post.data).readBigUInt64LE() === expected);
      }
      assert(ok, name + ' ' + ARMS[i] + ' failed valid input ' + idx + ' or post-state check');
      validCount[i]++; sums[i] += cu[i];
    }
    // Cross-check published baseline columns when present
    const pubCols = pubLines[pubOffset + idx].split(',');
    assert.equal(pubCols.slice(0, 7).join(','), [name, idx, ...vec, expected].join(','));
    for (const [colIdx, arm] of [[7, 'root'], [8, 'rt'], [9, 'rs']]) {
      const ai = ARMS.indexOf(arm);
      if (ai !== -1 && String(cu[ai]) !== pubCols[colIdx]) baselineDiffs++;
    }
    writeSync(obsFd, [name, idx, ...vec, expected, ...cu].join(',') + '\n');
  }

  const refSummary = ARMS.map(() => ({ custom: 0, other: 0, success: 0, cuSum: 0 }));
  const refCases = [...DOMAIN_BAD.map(v => ['domain', v]), ...MALFORMED.map(k => [k, VECTORS[0]])];
  for (let rIdx = 0; rIdx < refCases.length; rIdx++) {
    const [kind, vec] = refCases[rIdx];
    const cu = vms.map((vm, i) => {
      if (kind === 'wrongOwner') resetAccount(vm, OTHER_OWNER, 8);
      if (kind === 'length') resetAccount(vm, PROGRAM, 16);
      const o = classifyRefusal(vm.simulateTransaction(buildTx(vm, vec, kind)));
      if (kind === 'wrongOwner' || kind === 'length') resetAccount(vm, PROGRAM, 8);
      assert(o.kind === 'custom' && /^\d+$/.test(o.code), name + ' ' + ARMS[i] + ' expected custom refusal for ' + kind);
      refSummary[i][o.kind]++; refSummary[i].cuSum += o.cu;
      writeSync(refFd, [name, kind, ...vec, ARMS[i], o.kind, o.code, o.cu, ''].join(',') + '\n');
      return o.cu;
    });
    const pubCols = pubLines[pubOffset + 10000 + rIdx].split(',');
    assert.equal(pubCols.slice(0, 7).join(','), [name, kind, ...vec, 'reject'].join(','));
    for (const [colIdx, arm] of [[7, 'root'], [8, 'rt'], [9, 'rs']]) {
      const ai = ARMS.indexOf(arm);
      if (ai !== -1 && String(cu[ai]) !== pubCols[colIdx]) baselineDiffs++;
    }
    writeSync(obsFd, [name, kind, ...vec, 'reject', ...cu].join(',') + '\n');
  }
  opResults.push({ name, group, arms: Object.fromEntries(ARMS.map((a, i) => [a, { valid: validCount[i], mismatches: mismatches[i], sum: sums[i], refusals: refSummary[i] }])) });
}
closeSync(obsFd); closeSync(refFd);
assert.equal(baselineDiffs, 0, `Baseline CU differed from published CSV on ${baselineDiffs} cells!`);
writeFileSync(resolve(OUT_DIR, `${tag}-meta.json`), JSON.stringify({
  samples: SAMPLES, arms: ARMS, only: ONLY, node: process.version,
  litesvm: JSON.parse(readFileSync(resolve(ROOT, '.deps/node/node_modules/litesvm/package.json'))).version,
  kit: JSON.parse(readFileSync(resolve(ROOT, '.deps/node/node_modules/@solana/kit/package.json'))).version,
  platform: `${process.platform}-${process.arch}`, vectorHash, baselineDiffs,
  obsSha256: sha(readFileSync(obsPath)), refSha256: sha(readFileSync(refPath)),
  operations: opResults,
}, null, 2) + '\n');
console.log(`${tag}: ${opResults.length} workload(s), samples=${SAMPLES}, baselineDiffs=${baselineDiffs}`);
