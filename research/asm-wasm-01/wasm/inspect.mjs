import fs from 'node:fs';
const path = process.argv[2] || 'wasm/checked_debit.wasm';
const wasmModule = new WebAssembly.Module(fs.readFileSync(path));
const result = { imports: WebAssembly.Module.imports(wasmModule), exports: WebAssembly.Module.exports(wasmModule) };
process.stdout.write(JSON.stringify(result, null, 2) + '\n');
