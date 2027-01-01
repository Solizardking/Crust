// Deterministic runner for the import-free wasm32 checked-debit module.
'use strict';
const fs = require('node:fs');
const wasmPath = process.argv[2];
const vectorsPath = process.argv[3];
if (!wasmPath || !vectorsPath) throw new Error('usage: node run.js module.wasm vectors.json');
(async () => {
  const bytes = fs.readFileSync(wasmPath);
  const module = await WebAssembly.compile(bytes);
  const imports = WebAssembly.Module.imports(module);
  if (imports.length !== 0) throw new Error(`unexpected imports: ${JSON.stringify(imports)}`);
  const instance = await WebAssembly.instantiate(module, {});
  const exports = instance.exports;
  const required = ['checked_debit_bae','checked_debit_bea','checked_debit_abe','checked_debit_aeb','checked_debit_eba','checked_debit_eab'];
  for (const name of required) if (typeof exports[name] !== 'function') throw new Error(`missing export ${name}`);
  if (!(exports.memory instanceof WebAssembly.Memory)) throw new Error('memory export missing');
  const permutations = {
    bae: ['balance','amount','expected'],
    bea: ['balance','expected','amount'],
    abe: ['amount','balance','expected'],
    aeb: ['amount','expected','balance'],
    eba: ['expected','balance','amount'],
    eab: ['expected','amount','balance'],
  };
  const vectors = JSON.parse(fs.readFileSync(vectorsPath, 'utf8'));
  for (const [perm, order] of Object.entries(permutations)) {
    for (let i = 0; i < vectors.length; i++) {
      const v = vectors[i];
      const args = order.map(k => BigInt(v[k]));
      const actual = exports[`checked_debit_${perm}`](...args);
      if (actual !== 0 && actual !== 1) throw new Error(`non-i32-bool result ${actual}`);
      process.stdout.write(`${i}\t${perm}\t${actual}\n`);
    }
  }
})().catch((err) => { console.error(err); process.exit(1); });
