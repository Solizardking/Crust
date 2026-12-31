/**
 * Crust SDK for TypeScript: check a build against its receipt, make instructions, read accounts.
 *
 * No dependencies, and it runs in browsers too. Nothing here holds a key, signs, or contacts a
 * network. Addresses are base58 strings and u64 values are bigint. Guide: sdk/README.md.
 */

export type Kind = "u64" | "pubkey";
export type Value = bigint | string;

export interface Idl {
  metadata: { name: string };
  instructions: {
    name: string;
    discriminator: number[];
    accounts: { name: string; signer?: boolean; writable?: boolean; address?: string; pda?: { seeds: { kind: string; path: string }[] } }[];
    args: { name: string; type: string }[];
  }[];
  accounts: { name: string; discriminator: number[] }[];
  types: { name: string; type: { kind: string; fields: { name: string; type: string }[] } }[];
  errors: { code: number; name: string; msg: string }[];
}

export interface AccountMeta { address: string; signer: boolean; writable: boolean }
/** Unsigned. Hand it to your wallet or client library. */
export interface Instruction { programId: string; accounts: AccountMeta[]; data: Uint8Array }

/** What `crust program` writes as `<name>.proof.json`. */
export interface Receipt {
  schema: string;
  program: string;
  network: string;
  source_sha256: string;
  elf_sha256: string;
  elf_bytes: number;
  status: string;
  bytes: { status: string };
  rules: { instruction: string; rule: string; line: number; status: string }[];
  limits: string[];
}

export const SYSTEM_PROGRAM = "11111111111111111111111111111111";
export const TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";

const ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const B58_VAL = new Int8Array(128).fill(-1);
for (let i = 0; i < ALPHABET.length; i++) B58_VAL[ALPHABET.charCodeAt(i)] = i;
const SIZE: Record<Kind, number> = { u64: 8, pubkey: 32 };
const RUNTIME: Record<number, string> = {
  1: "an account is wrong: owner, type, signature, not writable, or a different token",
  2: "arithmetic failed, or trap or assert stopped it",
  3: "no instruction matches the accounts and data sent, or one account was given twice",
  4: "not enough SOL or tokens to send",
};
const PDA_END = new TextEncoder().encode("ProgramDerivedAddress");
const PDA_CACHE_MAX = 4096;

/** 32 bytes as base58. */
const B58_9 = 7427658739644928n; // 58^9 < Number.MAX_SAFE_INTEGER

export function address(raw: Uint8Array): string {
  if (raw.length !== 32) throw new Error(`an address has 32 bytes, not ${raw.length}`);
  let zeros = 0;
  while (zeros < 32 && raw[zeros] === 0) zeros++;
  if (zeros === 32) return SYSTEM_PROGRAM;
  let number = 0n;
  for (let i = zeros; i < 32; i++) number = (number << 8n) | BigInt(raw[i]!);
  const digits: string[] = [];
  while (number >= B58_9) {
    let rem = Number(number % B58_9);
    number /= B58_9;
    for (let k = 0; k < 9; k++) {
      const q = Math.floor(rem / 58);
      digits.push(ALPHABET[rem - q * 58]!);
      rem = q;
    }
  }
  let rem = Number(number);
  while (rem > 0) {
    const q = Math.floor(rem / 58);
    digits.push(ALPHABET[rem - q * 58]!);
    rem = q;
  }
  digits.reverse();
  return zeros ? "1".repeat(zeros) + digits.join("") : digits.join("");
}

/** A base58 address as 32 bytes. Refuses anything that is not one. */
export function addressBytes(text: string): Uint8Array {
  if (typeof text !== "string" || text.length < 32 || text.length > 44) {
    throw new Error(`not a Solana address: ${JSON.stringify(text)}`);
  }
  let number = 0n;
  let leadingOnes = 0;
  let inLeading = true;
  for (let i = 0; i < text.length; i++) {
    const code = text.charCodeAt(i);
    const d = code < 128 ? B58_VAL[code]! : -1;
    if (d < 0) throw new Error(`not a Solana address: ${JSON.stringify(text)}`);
    if (inLeading) {
      if (d === 0) leadingOnes++;
      else inLeading = false;
    }
    number = number * 58n + BigInt(d);
  }
  if (number >> 256n) throw new Error(`not a Solana address: ${JSON.stringify(text)}`);
  const raw = new Uint8Array(32);
  let n = number;
  for (let i = 31; i >= 0; i--) {
    raw[i] = Number(n & 255n);
    n >>= 8n;
  }
  let zeroBytes = 0;
  while (zeroBytes < 32 && raw[zeroBytes] === 0) zeroBytes++;
  if (leadingOnes !== zeroBytes) throw new Error(`not a Solana address: ${JSON.stringify(text)}`);
  return raw;
}

function join(...parts: Uint8Array[]): Uint8Array<ArrayBuffer> {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
}

function u64(name: string, value: unknown): Uint8Array {
  if (typeof value !== "bigint" || value < 0n || value >> 64n) throw new Error(`${name} must be a bigint from 0 to 2^64 - 1`);
  const out = new Uint8Array(8);
  new DataView(out.buffer).setBigUint64(0, value, true);
  return out;
}

async function sha256(data: Uint8Array): Promise<Uint8Array> {
  const buf = data.byteOffset === 0 && data.byteLength === data.buffer.byteLength && data.buffer instanceof ArrayBuffer
    ? data as Uint8Array<ArrayBuffer>
    : join(data);
  return new Uint8Array(await crypto.subtle.digest("SHA-256", buf));
}

/** SHA-256 as lowercase hex, as written in receipts. */
export async function digest(data: Uint8Array): Promise<string> {
  return Array.from(await sha256(data), (b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * Does this receipt describe these exact files, and does it say that everything was proved?
 * Returns the problems found; an empty list means none.
 *
 * This compares hashes and verdicts. It does not prove anything again, so it catches a mix-up and
 * not a forged receipt. For that, run `crust program <source> --receipt <receipt>`.
 */
export async function matchReceipt(receipt: Receipt, elf: Uint8Array, source: string): Promise<string[]> {
  if (receipt?.schema !== "crust/program-proof/v1") return ["this is not a crust/program-proof/v1 receipt"];
  const wrong: string[] = [];
  if (receipt.elf_sha256 !== await digest(elf)) wrong.push("the receipt is about a different program");
  if (receipt.source_sha256 !== await digest(new TextEncoder().encode(source))) wrong.push("the receipt is about a different source file");
  if (receipt.status !== "proved" || receipt.bytes?.status !== "proved" || !Array.isArray(receipt.rules)
    || receipt.rules.some((r) => r.status !== "proved")) wrong.push("the receipt does not say that everything was proved");
  else if (!receipt.rules.length) wrong.push("the program has no rules, so none were proved");
  return wrong;
}

interface InsPlan {
  disc: Uint8Array;
  knownAccounts: Set<string>;
  knownArgs: Set<string>;
  accounts: { name: string; address?: string; pdaPath?: string; signer: boolean; writable: boolean }[];
  args: { name: string; type: string }[];
  dataLen: number;
  allKnownTypes: boolean;
}

interface AcctPlan {
  tag: Uint8Array;
  fields: { name: string; kind: Kind }[];
  space: number;
  reserve: bigint;
}

/** One program at one address. */
export class App {
  readonly idl: Idl;
  readonly programId: string;
  private readonly programBytes: Uint8Array;
  private readonly insPlans = new Map<string, InsPlan>();
  private readonly acctPlans = new Map<string, AcctPlan>();
  private readonly errorMap = new Map<number, string>();
  private readonly pdaCache = new Map<string, string>();

  constructor(idl: Idl, programId: string) {
    this.programBytes = addressBytes(programId);
    this.idl = idl;
    this.programId = programId;
    for (const e of idl.errors) this.errorMap.set(e.code, e.msg);
    for (const ins of idl.instructions) {
      const disc = Uint8Array.from(ins.discriminator);
      let dataLen = disc.length;
      let allKnownTypes = true;
      for (const a of ins.args) {
        if (a.type === "u64") dataLen += 8;
        else if (a.type === "pubkey") dataLen += 32;
        else allKnownTypes = false;
      }
      this.insPlans.set(ins.name, {
        disc,
        knownAccounts: new Set(ins.accounts.map((a) => a.name)),
        knownArgs: new Set(ins.args.map((a) => a.name)),
        accounts: ins.accounts.map((a) => ({
          name: a.name,
          address: a.address,
          pdaPath: a.pda ? (a.pda.seeds[0]?.path ?? "") : undefined,
          signer: a.signer ?? false,
          writable: a.writable ?? false,
        })),
        args: ins.args,
        dataLen,
        allKnownTypes,
      });
    }
    const tagByName = new Map(idl.accounts.map((a) => [a.name, Uint8Array.from(a.discriminator)]));
    for (const t of idl.types) {
      const tag = tagByName.get(t.name);
      if (tag && t.type.fields.every((f) => f.type === "u64" || f.type === "pubkey")) {
        const fields = t.type.fields.map((f) => ({ name: f.name, kind: f.type as Kind }));
        const space = fields.reduce((n, f) => n + SIZE[f.kind], tag.length);
        this.acctPlans.set(t.name, { tag, fields, space, reserve: BigInt((128 + space) * 6960) });
      }
    }
  }

  /** Fixed programs and the vault authority are filled in. Everything else must be given, and nothing extra. */
  async instruction(name: string, accounts: Record<string, string>, args: Record<string, Value> = {}): Promise<Instruction> {
    const plan = this.insPlans.get(name);
    if (!plan) find(this.idl.instructions, name, "instruction");
    const p = plan!;
    for (const given of Object.keys(accounts)) if (!p.knownAccounts.has(given)) throw new Error(`${name}: unknown account ${given}`);
    for (const given of Object.keys(args)) if (!p.knownArgs.has(given)) throw new Error(`${name}: unknown value ${given}`);
    const metas: AccountMeta[] = new Array(p.accounts.length);
    for (let i = 0; i < p.accounts.length; i++) {
      const a = p.accounts[i]!;
      let key = Object.hasOwn(accounts, a.name) ? accounts[a.name] : undefined;
      if (a.address !== undefined) {
        if ((key ?? a.address) !== a.address) throw new Error(`${name}: ${a.name} is always ${a.address}`);
        key = a.address;
      } else if (a.pdaPath !== undefined) {
        const holder = Object.hasOwn(accounts, a.pdaPath) ? accounts[a.pdaPath] : undefined;
        if (holder === undefined) throw new Error(`${name}: missing account ${a.pdaPath}`);
        const right = await this.authority(holder);
        if ((key ?? right) !== right) throw new Error(`${name}: ${a.name} must be ${right}`);
        key = right;
      } else {
        if (key === undefined) throw new Error(`${name}: missing account ${a.name}`);
        addressBytes(key);
      }
      metas[i] = { address: key, signer: a.signer, writable: a.writable };
    }
    if (p.allKnownTypes) {
      const out = new Uint8Array(p.dataLen);
      out.set(p.disc, 0);
      const view = new DataView(out.buffer);
      let at = p.disc.length;
      for (const a of p.args) {
        if (!Object.hasOwn(args, a.name)) throw new Error(`${name}: missing value ${a.name}`);
        const value = args[a.name];
        if (a.type === "u64") {
          if (typeof value !== "bigint" || value < 0n || value >> 64n) {
            throw new Error(`${a.name} must be a bigint from 0 to 2^64 - 1`);
          }
          view.setBigUint64(at, value, true);
          at += 8;
        } else {
          out.set(addressBytes(value as string), at);
          at += 32;
        }
      }
      return { programId: this.programId, accounts: metas, data: out };
    }
    const data: Uint8Array[] = [p.disc];
    for (const a of p.args) {
      if (!Object.hasOwn(args, a.name)) throw new Error(`${name}: missing value ${a.name}`);
      const value = args[a.name];
      data.push(kind(a) === "u64" ? u64(a.name, value) : addressBytes(value as string));
    }
    return { programId: this.programId, accounts: metas, data: join(...data) };
  }

  private fields(account: string) {
    return find(this.idl.types, account, "account type").type.fields.map((f) => ({ name: f.name, kind: kind(f) }));
  }

  /** Bytes to allocate for a new account of this type. */
  space(account: string): number {
    const plan = this.acctPlans.get(account);
    if (plan) return plan.space;
    return this.fields(account).reduce((n, f) => n + SIZE[f.kind], 8);
  }

  /** Lamports a program account always keeps, so Solana does not delete it. */
  reserve(account: string): bigint {
    const plan = this.acctPlans.get(account);
    if (plan) return plan.reserve;
    return BigInt((128 + this.space(account)) * 6960);
  }

  /** Solana's create-account instruction. Send it in the same transaction as the `new` instruction. */
  create(account: string, created: string, payer: string): Instruction {
    addressBytes(created); addressBytes(payer);
    const out = new Uint8Array(52);
    const view = new DataView(out.buffer);
    view.setBigUint64(4, this.reserve(account), true);
    view.setBigUint64(12, BigInt(this.space(account)), true);
    out.set(this.programBytes, 20);
    return { programId: SYSTEM_PROGRAM, data: out,
      accounts: [{ address: payer, signer: true, writable: true }, { address: created, signer: true, writable: true }] };
  }

  /** The address that owns the token vaults of `holder`. Only the program can approve its transfers. */
  async authority(holder: string): Promise<string> {
    const cached = this.pdaCache.get(holder);
    if (cached !== undefined) return cached;
    const seed = addressBytes(holder);
    const buf = new Uint8Array(32 + 1 + 32 + PDA_END.length);
    buf.set(seed, 0);
    buf.set(this.programBytes, 33);
    buf.set(PDA_END, 65);
    for (let bump = 255; bump >= 0; bump--) {
      buf[32] = bump;
      const raw = await sha256(buf);
      if (!onCurve(raw)) {
        const out = address(raw);
        if (this.pdaCache.size >= PDA_CACHE_MAX) this.pdaCache.clear();
        this.pdaCache.set(holder, out);
        return out;
      }
    }
    throw new Error("no derived address");
  }

  /** Read an account's fields. Check that the account belongs to `programId` before you trust them. */
  decode(account: string, data: Uint8Array): Record<string, Value> {
    const plan = this.acctPlans.get(account);
    const tag = plan ? plan.tag : find(this.idl.accounts, account, "account type").discriminator;
    const expectedSpace = plan ? plan.space : this.space(account);
    if (data.length !== expectedSpace) throw new Error(`these bytes are not a ${account} account`);
    for (let i = 0; i < tag.length; i++) {
      if (data[i] !== tag[i]) throw new Error(`these bytes are not a ${account} account`);
    }
    const fields = plan ? plan.fields : this.fields(account);
    const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
    const out: Record<string, Value> = {};
    let at = tag.length;
    for (const f of fields) {
      if (f.kind === "u64") {
        out[f.name] = view.getBigUint64(at, true);
        at += 8;
      } else {
        out[f.name] = address(data.subarray(at, at + 32));
        at += 32;
      }
    }
    return out;
  }

  /** What an error code from this program means. */
  explain(code: number): string {
    return this.errorMap.get(code) ?? RUNTIME[code] ?? `unknown error ${code}`;
  }
}

function find<T extends { name: string }>(list: T[], name: string, what: string): T {
  const found = list.find((x) => x.name === name);
  if (!found) throw new Error(`unknown ${what} ${JSON.stringify(name)}. There is: ${list.map((x) => x.name).join(", ")}`);
  return found;
}

function kind(field: { name: string; type: string }): Kind {
  if (field.type !== "u64" && field.type !== "pubkey") throw new Error(`${field.name}: unsupported type ${JSON.stringify(field.type)}`);
  return field.type;
}

const P = 2n ** 255n - 19n;
function power(base: bigint, exponent: bigint): bigint {
  let out = 1n;
  for (base %= P; exponent; exponent >>= 1n, base = base * base % P) if (exponent & 1n) out = out * base % P;
  return out;
}
const D = (P - 121665n) * power(121666n, P - 2n) % P;

/** Is this the y coordinate of an ed25519 point? A derived address is one that is not. */
function onCurve(raw: Uint8Array): boolean {
  let y = 0n;
  for (let i = 31; i >= 0; i--) y = y << 8n | BigInt(i === 31 ? raw[i]! & 127 : raw[i]!);
  const yy = y * y % P, square = (yy + P - 1n) * power(D * yy + 1n, P - 2n) % P;
  return square === 0n || power(square, (P - 1n) / 2n) === 1n;
}
