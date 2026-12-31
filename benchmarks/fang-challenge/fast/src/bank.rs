//! Runs the swaps of whole markets, in the order of the ledger, and adds up what they change.
//!
//! The rules are those of the banks of CV-14 to CV-17 as `crust_engine.py` uses them. What those can do and this window does not need,
//! such as an account that grows or gets another owner, is refused here.
use crate::corpus::{known, no, sha, text, Account, Block, Bytes, Key, Table, Transaction, R};
use crate::state::{Limits, Past};
use crate::vm::{self, Caller, Frame, Held, Machine, Program, Region, INPUT, SPARE};
use std::collections::{HashMap, HashSet};

pub const FEE: u64 = 5000;
const AGE: usize = 150;
const LANES: usize = 1024;
const RENT: &str = "SysvarRent111111111111111111111111111111111";

/// A sum of account hashes: 1024 numbers of 16 bits, each with its own overflow.
#[derive(Clone)]
pub struct Lattice(pub Box<[u16; LANES]>);

impl Lattice {
    pub fn zero() -> Self {
        Lattice(Box::new([0; LANES]))
    }
    pub fn of(key: &Key, account: &Account) -> Self {
        let mut found = Self::zero();
        if account.lamports != 0 {
            let mut h = blake3::Hasher::new();
            h.update(&account.lamports.to_le_bytes()).update(&account.data).update(&[account.executable as u8]).update(&account.owner).update(key);
            let mut raw = [0; 2 * LANES];
            h.finalize_xof().fill(&mut raw);
            found.0.iter_mut().zip(raw.chunks_exact(2)).for_each(|(x, r)| *x = u16::from_le_bytes([r[0], r[1]]));
        }
        found
    }
    pub fn add(&mut self, other: &Lattice) {
        self.0.iter_mut().zip(other.0.iter()).for_each(|(x, y)| *x = x.wrapping_add(*y));
    }
    pub fn take(&mut self, other: &Lattice) {
        self.0.iter_mut().zip(other.0.iter()).for_each(|(x, y)| *x = x.wrapping_sub(*y));
    }
    pub fn bytes(&self) -> Vec<u8> {
        self.0.iter().flat_map(|x| x.to_le_bytes()).collect()
    }
}

/// The programs of the window, and the least that an account has to hold for each of its bytes.
pub struct Programs {
    pub system: u32,
    pub swap: u32,
    pub token: u32,
    /// The owner of the accounts of the runtime.
    pub sysvars: Key,
    pub code: [Program; 2],
    pub per_byte: u64,
    /// The accounts that hold the code of the swap and of the token program.
    holders: [u32; 2],
    /// The number of each market, by the number of its account. The others have `NONE`.
    markets: Vec<u32>,
}

const NONE: u32 = u32::MAX;

impl Programs {
    pub fn read(table: &Table) -> R<Programs> {
        let loader = known("BPFLoaderUpgradeab1e11111111111111111111111");
        let place = |name: &str| table.places.get(&known(name)).copied().ok_or(format!("no account {name}"));
        let load = |n: u32| -> R<(Program, u32)> {
            let program = &table.accounts[n as usize];
            if program.owner != loader || !program.executable || program.data.len() != 36 || program.data[..4] != [2, 0, 0, 0] {
                return no("a program of another loader");
            }
            let held = table.get(&program.data[4..].try_into().unwrap()).ok_or("a program without its data")?;
            if held.owner != loader || held.data.get(..4) != Some(&[3, 0, 0, 0]) || held.data.len() < 45 {
                return no("a program without its data");
            }
            Ok((Program::load(&held.data[45..])?, table.places[&program.data[4..]]))
        };
        let (swap, token) = (place("HqNpftoR7UBzCEm4tt6uiXfE8FjkzqgbZAZdPpmkDTKd")?, place("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")?);
        let rent = Bytes::new(&table.accounts[place(RENT)? as usize].data).take(16)?.to_vec();
        let threshold = f64::from_le_bytes(rent[8..].try_into().unwrap());
        if !(1.0..=4.0).contains(&threshold) || threshold.fract() != 0.0 {
            return no("another rule of rent");
        }
        let per_byte = u64::from_le_bytes(rent[..8].try_into().unwrap()).checked_mul(threshold as u64).ok_or("another rule of rent")?;
        let ((first, one), (second, two)) = (load(swap)?, load(token)?);
        let (mut markets, owner) = (vec![NONE; table.keys.len()], table.keys[swap as usize]);
        for (count, n) in (0..table.keys.len()).filter(|&n| table.accounts[n].owner == owner).enumerate() {
            markets[n] = count as u32;
        }
        Ok(Programs {
            system: place("11111111111111111111111111111111")?, swap, token, sysvars: known("Sysvar1111111111111111111111111111111111111"), code: [first, second], per_byte,
            holders: [one, two], markets,
        })
    }
}

/// The numbers of the accounts of each transaction of a block or of a part of it, one after another, and its market.
#[derive(Default)]
pub struct Named {
    accounts: Vec<u32>,
    markets: Vec<u32>,
}

impl Named {
    pub fn read(table: &Table, programs: &Programs, raw: &[u8], transactions: &[Transaction]) -> R<Named> {
        let mut found = Named::default();
        for tx in transactions {
            let (first, mut market) = (found.accounts.len(), NONE);
            for k in 0..tx.count {
                found.accounts.push(*table.places.get(tx.key(raw, k)).ok_or("an account that does not exist")?);
            }
            for m in found.accounts[first..].iter().map(|&n| programs.markets[n as usize]).filter(|&m| m != NONE) {
                if std::mem::replace(&mut market, m) != NONE {
                    return no("a transaction that is not on one market");
                }
            }
            if market == NONE {
                return no("a transaction that is not on one market");
            }
            found.markets.push(market);
        }
        Ok(found)
    }
    pub fn join(parts: Vec<Named>) -> Named {
        let mut all = Named::default();
        for part in parts {
            all.accounts.extend(part.accounts);
            all.markets.extend(part.markets);
        }
        all
    }
}

/// What one worker found in one block.
pub struct Done {
    pub swaps: u64,
    pub signatures: u64,
    pub units: u64,
    /// What Solana counts against the limits of the block: the units, and more for signatures, locks, data and loaded accounts.
    pub cost: u64,
    /// The same for the account that costs most.
    pub costliest: u64,
    pub changes: Lattice,
}

/// What one worker did in all blocks. `named` and `wrote` hold numbers of accounts.
pub struct Part {
    pub named: Vec<bool>,
    pub wrote: Vec<bool>,
    pub accounts: HashMap<u32, Account>,
}

/// The accounts of a worker, and what it keeps between transactions.
struct Bank<'a> {
    table: &'a Table,
    programs: &'a Programs,
    state: Vec<Option<Account>>,
    /// The accounts of the transaction, by their position in it.
    here: Vec<u32>,
    owners: [Key; 3],
    /// The programs that are open, the last one on top.
    open: Vec<u8>,
    count: usize,
    spare: Vec<Frame>,
    derived: HashMap<Vec<u8>, Option<Key>>,
}

const SYSTEM: usize = 0;

impl<'a> Bank<'a> {
    fn new(table: &'a Table, programs: &'a Programs) -> Self {
        let owners = [programs.system, programs.swap, programs.token].map(|n| table.keys[n as usize]);
        Bank { table, programs, state: vec![None; table.keys.len()], here: vec![], owners, open: vec![], count: 0, spare: vec![], derived: HashMap::new() }
    }
    fn get(&self, n: u32) -> &Account {
        self.state[n as usize].as_ref().unwrap_or(&self.table.accounts[n as usize])
    }
    fn change(&mut self, n: u32) -> &mut Account {
        let table = self.table;
        self.state[n as usize].get_or_insert_with(|| table.accounts[n as usize].clone())
    }
    fn is_program(&self, n: u32) -> bool {
        n == self.programs.system || n == self.programs.swap || n == self.programs.token
    }
    fn minimum(&self, size: usize) -> u64 {
        (128 + size as u64) * self.programs.per_byte
    }

    /// One transaction whose signatures are good. Returns its units.
    fn execute(&mut self, tx: &crate::corpus::Transaction, raw: &[u8]) -> R<u64> {
        let here = std::mem::take(&mut self.here);
        let (mut signers, mut writable, mut before) = (0u64, 0u64, [(0u64, 0usize); 64]);
        for (n, &account) in here.iter().enumerate() {
            if here[..n].contains(&account) {
                return no("a transaction that names an account twice");
            }
            let held = self.get(account);
            before[n] = (held.lamports, held.data.len());
            let changes = n < tx.signers || tx.writable(n);
            if held.executable && (changes || !self.is_program(account)) || held.owner == self.programs.sysvars {
                return no("a program or an account of the runtime where a plain account belongs");
            }
            signers |= ((n < tx.signers) as u64) << n;
            writable |= (tx.writable(n) as u64) << n;
        }
        let fee = FEE * tx.signers as u64;
        let (system, minimum) = (self.owners[SYSTEM], self.minimum(0));
        let payer = self.change(here[0]);
        if payer.owner != system || !payer.data.is_empty() || payer.lamports < fee || payer.lamports - fee < minimum {
            return no("a wallet that cannot pay the fee");
        }
        payer.lamports -= fee;
        before[0].0 = payer.lamports;
        self.here = here;
        let limit: u64 = tx.instructions.iter().map(|i| if self.here[i.program as usize] == self.programs.system { 3_000 } else { 200_000 }).sum();
        let limit = limit.min(1_400_000);
        let mut left = limit;
        self.count = tx.instructions.len();
        for ins in &tx.instructions {
            self.open.clear();
            left -= self.one(ins.program, &raw[ins.accounts.clone()], &raw[ins.data.clone()], signers, writable, left)?;
        }
        for n in 0..self.here.len() {
            if writable >> n & 1 == 1 {
                let after = self.get(self.here[n]);
                if after.lamports == 0 {
                    return no("an account that is empty after a swap");
                }
                if after.lamports < self.minimum(after.data.len()) && (before[n].0 == 0 || after.lamports > before[n].0) {
                    return no("an account that holds too little");
                }
            }
        }
        Ok(limit - left)
    }

    /// One instruction, of the transaction or of a program. `accounts` are positions in the transaction. Returns its units.
    fn one(&mut self, program: u8, accounts: &[u8], data: &[u8], signers: u64, writable: u64, left: u64) -> R<u64> {
        let which = self.here[program as usize];
        if which == self.programs.system {
            if left < 150 {
                return no("no units for a System instruction");
            }
            self.transfer(accounts, data, signers, writable)?;
            return Ok(150);
        }
        let code = &self.programs.code[if which == self.programs.swap { 0 } else if which == self.programs.token { 1 } else { return no("another program") }];
        let mut frame = self.spare.pop().unwrap_or_default();
        self.fill(&mut frame, program, accounts, data, signers, writable)?;
        self.open.push(program);
        let (result, units) = vm::run(code, &mut frame, left, self)?;
        self.open.pop();
        if result != 0 {
            return Err(format!("a program that returned the error {result:#x}"));
        }
        self.keep(&frame)?;
        frame.clear();
        self.spare.push(frame);
        Ok(units)
    }

    fn transfer(&mut self, accounts: &[u8], data: &[u8], signers: u64, writable: u64) -> R<()> {
        let (&[from, to], Some(&[2, 0, 0, 0])) = (accounts, data.first_chunk::<4>()) else { return no("this System instruction") };
        if data.len() != 12 || writable >> from & writable >> to & 1 == 0 || from == to {
            return no("this System instruction");
        }
        if signers >> from & 1 == 0 {
            return no("a transfer without its signature");
        }
        let lamports = u64::from_le_bytes(data[4..].try_into().unwrap());
        let system = self.owners[SYSTEM];
        let payer = self.change(self.here[from as usize]);
        if !payer.data.is_empty() || payer.owner != system {
            return no("a transfer from an account that is not a plain wallet");
        }
        payer.lamports = payer.lamports.checked_sub(lamports).ok_or("a transfer of more than there is")?;
        let receiver = self.change(self.here[to as usize]);
        receiver.lamports = receiver.lamports.checked_add(lamports).ok_or("a balance that is too large")?;
        Ok(())
    }

    /// The memory that Solana gives a program.
    fn fill(&self, f: &mut Frame, program: u8, accounts: &[u8], data: &[u8], signers: u64, writable: u64) -> R<()> {
        (f.program, f.signers, f.writable) = (program, signers, writable);
        let owner = self.table.keys[self.here[program as usize] as usize];
        let (mut start, mut place, mut starts) = (INPUT, 0, [0u64; 64]);
        f.input.extend_from_slice(&(accounts.len() as u64).to_le_bytes());
        for (n, &position) in accounts.iter().enumerate() {
            if accounts[..n].contains(&position) {
                return no("an instruction that names an account twice");
            }
            let (number, bit) = (self.here[position as usize], |set: u64| (set >> position & 1) as u8);
            let a = self.get(number);
            starts[n] = start + (f.input.len() - place) as u64;
            f.input.extend_from_slice(&[255, bit(signers), bit(writable), a.executable as u8, 0, 0, 0, 0]);
            f.input.extend_from_slice(&self.table.keys[number as usize]);
            f.input.extend_from_slice(&a.owner);
            f.input.extend_from_slice(&a.lamports.to_le_bytes());
            f.input.extend_from_slice(&(a.data.len() as u64).to_le_bytes());
            let size = f.input.len() - place;
            f.regions.push(Region { start, place, size, writable: true, written: false });
            f.accounts.push(Held { position, head: f.input.len() - 48, region: f.regions.len() });
            start += size as u64;
            place = f.input.len();
            f.input.extend_from_slice(&a.data);
            f.regions.push(Region { start, place, size: a.data.len(), writable: bit(writable) == 1 && a.owner == owner, written: false });
            start += a.data.len() as u64 + SPARE;
            place = f.input.len();
            f.input.extend_from_slice(&[0; 8][..a.data.len().wrapping_neg() % 8]);
            f.input.extend_from_slice(&[255; 8]);
        }
        f.input.extend_from_slice(&(data.len() as u64).to_le_bytes());
        f.data_at = start + (f.input.len() - place) as u64;
        f.input.extend_from_slice(data);
        f.input.extend_from_slice(&owner);
        let end = start + (f.input.len() - place) as u64;
        f.input.extend_from_slice(&[0; 8][..(end.wrapping_neg() % 8) as usize]);
        for at in &starts[..accounts.len()] {
            f.input.extend_from_slice(&at.to_le_bytes());
        }
        f.regions.push(Region { start, place, size: f.input.len() - place, writable: true, written: false });
        Ok(())
    }

    /// Gives one account what the program made of it, and returns by how much its balance changed.
    fn settle(&mut self, f: &Frame, held: &Held) -> R<i128> {
        let (number, region) = (self.here[held.position as usize], &f.regions[held.region]);
        let head = &f.input[held.head..held.head + 48];
        let lamports = u64::from_le_bytes(head[32..40].try_into().unwrap());
        let old = self.get(number);
        if old.owner != head[..32] || head[40..] != (region.size as u64).to_le_bytes() {
            return no("an account with another owner or length");
        }
        let before = old.lamports;
        if lamports != before {
            if lamports < before && old.owner != self.table.keys[self.here[f.program as usize] as usize] {
                return no("a program that takes from an account that is not its own");
            }
            if f.writable >> held.position & 1 == 0 {
                return no("a change of a read-only balance");
            }
            self.change(number).lamports = lamports;
        }
        if region.written {
            self.change(number).data.copy_from_slice(&f.input[region.place..region.place + region.size]);
        }
        Ok(lamports as i128 - before as i128)
    }

    fn keep(&mut self, f: &Frame) -> R<()> {
        let mut total = 0;
        for held in &f.accounts {
            total += self.settle(f, held)?;
        }
        if total != 0 { no("lamports that appear or disappear") } else { Ok(()) }
    }

    fn derive(&mut self, seeds: &[Vec<u8>], program: &Key) -> R<Key> {
        if seeds.len() > 16 || seeds.iter().any(|s| s.len() > 32) {
            return no("too many or too long seeds");
        }
        let joined = [&seeds.concat()[..], program].concat();
        let found = self.derived.entry(joined).or_insert_with_key(|joined| {
            let found = sha(&[joined, b"ProgramDerivedAddress"]);
            curve25519_dalek::edwards::CompressedEdwardsY(found).decompress().is_none().then_some(found)
        });
        found.ok_or("seeds without an address".into())
    }
}

fn ranges(m: &Machine, at: u64, count: u64) -> R<Vec<(u64, u64)>> {
    let raw = m.read(at, count.checked_mul(16).ok_or("a list that is too long")?, 8)?;
    Ok(raw.chunks_exact(16).map(|r| (u64::from_le_bytes(r[..8].try_into().unwrap()), u64::from_le_bytes(r[8..].try_into().unwrap()))).collect())
}

impl Caller for Bank<'_> {
    /// `sol_invoke_signed_c`. The order of the steps is that of `research/cv16/invoke.py`.
    fn invoke(&mut self, m: &mut Machine, [instruction, infos, listed, seeds, lists]: [u64; 5]) -> R<()> {
        m.pay(946)?;
        let mut r = Bytes::new(m.read(instruction, 40, 8)?);
        let (program_at, metas, count, data_at, size) = (r.u64()?, r.u64()?, r.u64()?, r.u64()?, r.u64()?);
        if count > 64 || size > 10_240 || listed > 255 || lists > 16 {
            return no("a call with too many accounts, signers or too much data");
        }
        let called: Key = m.read(program_at, 32, 1)?.try_into().unwrap();
        let position = |bank: &Self, key: &[u8]| bank.here.iter().position(|&n| bank.table.keys[n as usize] == key).ok_or("an account that the transaction does not name");
        let (mut accounts, mut signers, mut writable) = (vec![], 0u64, 0u64);
        for row in m.read(metas, 16 * count, 8)?.chunks_exact(16) {
            if row[8] > 1 || row[9] > 1 {
                return no("an account flag that is not 0 or 1");
            }
            let n = position(self, m.read(u64::from_le_bytes(row[..8].try_into().unwrap()), 32, 1)?)?;
            accounts.push(n as u8);
            writable |= (row[8] as u64) << n;
            signers |= (row[9] as u64) << n;
        }
        let data = m.read(data_at, size, 1)?.to_vec();
        m.pay(size / 250 + 34 * count / 250)?;
        let caller = self.table.keys[self.here[m.frame.program as usize] as usize];
        let mut own = 0u64;
        for (at, many) in ranges(m, seeds, lists)? {
            if many > 16 {
                return no("too many seeds");
            }
            let parts = ranges(m, at, many)?.into_iter().map(|(at, size)| m.read(at, size, 1).map(|s| s.to_vec())).collect::<R<Vec<_>>>()?;
            let key = self.derive(&parts, &caller)?;
            if let Ok(n) = position(self, &key) {
                own |= 1 << n;
            }
        }
        let program = position(self, &called)? as u8;
        if ![self.programs.system, self.programs.swap, self.programs.token].contains(&self.here[program as usize]) {
            return no("a call to another program");
        }
        self.count += 1;
        let has = |m: &Machine, n: u8| m.frame.accounts.iter().position(|a| a.position == n);
        if writable & !m.frame.writable != 0 || signers & !(m.frame.signers | own) != 0 {
            return no("a right that the caller does not have");
        }
        if has(m, program).is_none() || accounts.iter().any(|&n| has(m, n).is_none()) {
            return no("an account that the caller does not have");
        }

        // The rows of the caller's list, and where it keeps the length of each account. Every pointer has to be the one from the input.
        if infos.checked_add(56 * listed).is_none_or(|end| end >= INPUT) {
            return no("an account list in the input");
        }
        let rows: Vec<[u64; 5]> = m.read(infos, 56 * listed, 8)?.chunks_exact(56)
            .map(|r| std::array::from_fn(|n| u64::from_le_bytes(r[8 * n..8 * n + 8].try_into().unwrap()))).collect();
        m.pay(listed * 80 / 250)?;
        let named: Vec<Key> = rows.iter().map(|r| Ok(m.read(r[0], 32, 1)?.try_into().unwrap())).collect::<R<_>>()?;
        let mut lengths = vec![];
        for &n in &accounts {
            let number = self.here[n as usize];
            let account = self.get(number);
            if account.executable {
                m.pay(account.data.len() as u64 / 250)?;
                continue;
            }
            let row = named.iter().position(|k| *k == self.table.keys[number as usize]).ok_or("an account that is not in the list")?;
            let held = has(m, n).unwrap();
            let region = &m.frame.regions[m.frame.accounts[held].region];
            let start = region.start;
            let [key, lamports, now, data, owner] = rows[row];
            if (key, owner, lamports, data) != (start - 80, start - 48, start - 16, start) {
                return no("an account list that points to another place");
            }
            if now != region.size as u64 {
                return no("an account with another length");
            }
            m.pay(now / 250)?;
            lengths.push(held);
        }

        // The callee sees what the caller did.
        let mut moved = 0;
        for &held in &lengths {
            moved += self.settle(m.frame, &m.frame.accounts[held])?;
        }
        if self.open.contains(&program) && *self.open.last().unwrap() != program {
            return no("a program that is open further up");
        }
        if moved != 0 || self.count > 64 || self.open.len() == 9 {
            return no("lamports that moved in part, too many instructions, or programs nested too deep");
        }
        let units = self.one(program, &accounts, &data, signers, writable, m.left)?;
        m.pay(units)?;

        // The caller sees what the callee did.
        for held in lengths {
            let Held { position, head, region } = m.frame.accounts[held];
            if writable >> position & 1 == 1 {
                let after = self.get(self.here[position as usize]);
                let place = m.frame.regions[region].place;
                m.frame.input[head + 32..head + 40].copy_from_slice(&after.lamports.to_le_bytes());
                m.frame.input[place..place + after.data.len()].copy_from_slice(&after.data);
            }
        }
        Ok(())
    }
}

/// What a transaction costs, by the rules of `solana-cost-model` 4.5.1. `accounts` are its accounts before it runs, `units` what it used.
fn cost(tx: &Transaction, accounts: impl Iterator<Item = usize>, units: u64) -> u64 {
    let locks = tx.count - tx.readonly_signers - tx.readonly_others;
    let data: usize = tx.instructions.iter().map(|i| i.data.len()).sum();
    let loaded: usize = accounts.map(|size| 64 + size).sum();
    720 * tx.signers as u64 + 300 * locks as u64 + data as u64 / 4 + units + 8 * loaded.div_ceil(32 << 10) as u64
}

/// Runs the swaps of its own markets, block after block, and keeps what they change.
pub struct Worker<'a> {
    bank: Bank<'a>,
    past: &'a Past,
    limits: Limits,
    job: u32,
    jobs: u32,
    /// The newest blockhashes, before the block that comes next.
    allowed: Vec<Key>,
    named: Vec<bool>,
    wrote: Vec<bool>,
    seen: HashSet<Key>,
    /// The hash of each account that this worker wrote, after the block before, and where the hash of which account is.
    last: Vec<[u16; LANES]>,
    places: Vec<u32>,
    /// The last block that wrote each account, and what its transactions cost so far.
    spent: Vec<(u32, u64)>,
    count: u32,
}

impl<'a> Worker<'a> {
    /// `hashes` are the newest blockhashes before the first block.
    pub fn new(table: &'a Table, programs: &'a Programs, past: &'a Past, limits: Limits, hashes: &[Key], job: usize, jobs: usize) -> Self {
        let size = table.keys.len();
        Worker {
            bank: Bank::new(table, programs), past, limits, job: job as u32, jobs: jobs as u32, allowed: hashes[..hashes.len().min(AGE)].to_vec(),
            named: vec![false; size], wrote: vec![false; size], seen: HashSet::new(), last: vec![], places: vec![NONE; size], spent: vec![(0, 0); size], count: 0,
        }
    }

    /// The swaps of the next block.
    pub fn run(&mut self, block: &Block, named: &Named) -> R<Done> {
        let (table, programs, bank) = (self.bank.table, self.bank.programs, &mut self.bank);
        let mut done = Done { swaps: 0, signatures: 0, units: 0, cost: 0, costliest: 0, changes: Lattice::zero() };
        let (mut touched, mut first) = (vec![], 0);
        self.count += 1;
        for (tx, market) in block.transactions.iter().zip(&named.markets) {
            let here = &named.accounts[first..first + tx.count];
            first += tx.count;
            if market % self.jobs != self.job {
                continue;
            }
            if tx.count > 64 || !here.contains(&programs.swap) {
                return no("a transaction without the program of the swap");
            }
            let message = &block.raw[tx.message.clone()];
            let blockhash: &Key = block.raw[tx.blockhash..][..32].try_into().unwrap();
            if !self.allowed.contains(blockhash) {
                return no("a transaction that is too old, or from the future");
            }
            let hash: Key = blake3::Hasher::new().update(b"solana-tx-message-v1").update(message).finalize().into();
            if self.past.holds(blockhash, &hash) {
                return no("a transaction of an earlier block");
            }
            if !self.seen.insert(hash) {
                return no("a transaction that was there before");
            }
            for (k, &at) in here.iter().enumerate() {
                self.named[at as usize] = true;
                if tx.writable(k) && self.spent[at as usize].0 != self.count {
                    self.spent[at as usize] = (self.count, 0);
                    self.wrote[at as usize] = true;
                    touched.push(at);
                    if self.places[at as usize] == NONE {
                        self.places[at as usize] = self.last.len() as u32;
                        self.last.push(*Lattice::of(&table.keys[at as usize], &table.accounts[at as usize]).0);
                    }
                }
            }
            // A program brings the account with its code, unless the transaction names that one itself.
            let code = [programs.swap, programs.token].into_iter().zip(programs.holders).filter(|(p, h)| here.contains(p) && !here.contains(h)).map(|(_, h)| h);
            let loaded: Vec<usize> = here.iter().copied().chain(code).map(|n| bank.get(n).data.len()).collect();
            bank.here.clear();
            bank.here.extend_from_slice(here);
            let units = bank.execute(tx, &block.raw)?;
            let cost = cost(tx, loaded.into_iter(), units);
            for (_, &at) in here.iter().enumerate().filter(|(k, _)| tx.writable(*k)) {
                let spent = &mut self.spent[at as usize].1;
                *spent += cost;
                done.costliest = done.costliest.max(*spent);
                if *spent > self.limits.account {
                    return no("a block that writes too much to one account");
                }
            }
            done.units += units;
            done.cost += cost;
            done.swaps += 1;
            done.signatures += tx.signers as u64;
        }
        for at in touched {
            let new = Lattice::of(&table.keys[at as usize], bank.get(at));
            let old = &mut self.last[self.places[at as usize] as usize];
            for ((sum, new), old) in done.changes.0.iter_mut().zip(new.0.iter()).zip(old) {
                *sum = sum.wrapping_add(*new).wrapping_sub(std::mem::replace(old, *new));
            }
        }
        self.allowed.insert(0, block.tick);
        self.allowed.truncate(AGE);
        Ok(done)
    }

    pub fn end(self) -> Part {
        let accounts = self.bank.state.into_iter().enumerate().filter_map(|(n, a)| a.map(|a| (n as u32, a))).collect();
        Part { named: self.named, wrote: self.wrote, accounts }
    }
}

/// Compares the balances with a list that upstream made from the formula of the swap alone. Returns how many accounts it names.
pub fn books(list: &str, table: &Table, parts: &[Part]) -> R<u64> {
    let mut right = 0;
    for line in list.lines().filter(|l| !l.starts_with('#')) {
        let mut words = line.split_whitespace();
        let (kind, name) = (words.next().unwrap_or(""), words.next().unwrap_or(""));
        let places: &[usize] = match kind {
            "pool" => &[8, 16, 24, 32],
            "vault" | "purse" => &[64],
            "wallet" => &[],
            _ => return no("a line of another kind"),
        };
        let key: Key = bs58::decode(name).into_vec().ok().and_then(|k| k.try_into().ok()).ok_or("a wrong address")?;
        let n = *table.places.get(&key).ok_or("an account that does not exist")?;
        let account = parts.iter().filter(|p| p.wrote[n as usize]).find_map(|p| p.accounts.get(&n)).ok_or("an account that no swap changed")?;
        let mut have = vec![account.lamports];
        for &at in places {
            have.push(Bytes { raw: &account.data, at }.u64()?);
        }
        let want: Vec<u64> = words.map(|w| w.parse().map_err(|_| "a wrong number")).collect::<Result<_, _>>()?;
        if have != want {
            return Err(format!("{} holds {have:?}, and the list says {want:?}", text(&key)));
        }
        right += 1;
    }
    Ok(right)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::corpus::Bytes;
    use std::path::PathBuf;

    /// Compares this engine with the Python one on changed swaps. `crust_changes.py` says how to run it.
    #[test]
    #[ignore = "needs the corpus and the list of crust_changes.py"]
    fn changed_swaps_come_out_as_in_python() {
        let folder = PathBuf::from(std::env::var("FANG_CORPUS").unwrap());
        let list: Vec<(String, Option<(u64, String)>)> = serde_json::from_slice(&std::fs::read(std::env::var("FANG_CHANGES").unwrap()).unwrap()).unwrap();
        let table = Table::read(&folder).unwrap();
        let programs = Programs::read(&table).unwrap();
        let (mut same, mut refused, mut stricter) = (0, 0, std::collections::BTreeMap::new());
        for (hex, want) in &list {
            let raw: Vec<u8> = (0..hex.len() / 2).map(|n| u8::from_str_radix(&hex[2 * n..2 * n + 2], 16).unwrap()).collect();
            let found = (|| -> R<(u64, String)> {
                let mut r = Bytes::new(&raw);
                let tx = Transaction::read(&mut r)?;
                r.end()?;
                let mut bank = Bank::new(&table, &programs);
                for n in 0..tx.count {
                    bank.here.push(*table.places.get(tx.key(&raw, n)).ok_or("an account that does not exist")?);
                }
                let units = bank.execute(&tx, &raw)?;
                let mut total = Lattice::zero();
                for (n, new) in bank.state.iter().enumerate().filter_map(|(n, a)| Some((n, a.as_ref()?))) {
                    total.add(&Lattice::of(&table.keys[n], new));
                    total.take(&Lattice::of(&table.keys[n], &table.accounts[n]));
                }
                Ok((units, sha(&[&total.bytes()]).iter().map(|b| format!("{b:02x}")).collect()))
            })();
            match (found, want) {
                (Ok(found), Some(want)) => {
                    assert_eq!(found, *want, "{hex}");
                    same += 1;
                }
                (Ok(_), None) => panic!("accepted here only: {hex}"),
                (Err(_), None) => refused += 1,
                (Err(why), Some(_)) => *stricter.entry(why).or_insert(0) += 1,
            }
        }
        println!("{} changed swaps: {same} the same, {refused} refused by both, refused here only: {stricter:?}", list.len());
        assert!(same > 100 && refused > 100);
    }

    /// The first block is accepted up to exactly what it costs, and an earlier transaction only if it is not in it.
    #[test]
    #[ignore = "needs the corpus"]
    fn the_limits_are_exact() {
        let folder = PathBuf::from(std::env::var("FANG_CORPUS").unwrap());
        let (table, window) = (Table::read(&folder).unwrap(), crate::corpus::Window::read(&folder).unwrap());
        let programs = Programs::read(&table).unwrap();
        let hashes = crate::state::Parent::read(&folder).unwrap().blockhashes;
        let block = crate::corpus::read(window.raw(&window.rows[0], &mut window.unpacker().unwrap()).unwrap()).unwrap();
        let named = Named::read(&table, &programs, &block.raw, &block.transactions).unwrap();
        let past = Past::default();
        let run = |account| Worker::new(&table, &programs, &past, Limits { account, block: 0 }, &hashes, 0, 1).run(&block, &named);
        let done = run(u64::MAX).unwrap();
        println!("the block costs {}, one account {}", done.cost, done.costliest);
        assert_eq!(run(done.costliest).unwrap().cost, done.cost);
        assert_eq!(run(done.costliest - 1).err().unwrap(), "a block that writes too much to one account");
    }
}
