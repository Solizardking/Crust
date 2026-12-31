//! What a block changes besides its swaps, and the hash of the bank after it. A port of `crust_state.py`, which names its sources.
use crate::bank::{Lattice, FEE};
use crate::corpus::{file, known, no, sha, text, Account, Bytes, Key, Table, R};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::path::Path;

const REWARD_DISTANCE: u64 = 8;

// ---- what the blocks before the window hold

/// How much the transactions of one block may cost together, and those that write to one account.
#[derive(Clone, Copy)]
pub struct Limits {
    pub account: u64,
    pub block: u64,
}

/// The transactions of the last 300 slots before the window, as Agave writes them into a snapshot: by blockhash, 20 bytes of the hash of each.
#[derive(Default)]
pub struct Past(HashMap<Key, (usize, HashSet<[u8; 20]>)>);

impl Past {
    pub fn read(folder: &Path) -> R<Past> {
        Self::of(&file(&folder.join("parent/status_cache"))?, &file(&folder.join("parent/roots.bin"))?)
    }

    fn of(raw: &[u8], roots: &[u8]) -> R<Past> {
        let (r, mut found, mut slots) = (&mut Bytes::new(raw), HashMap::<Key, (usize, HashSet<_>)>::new(), vec![]);
        for _ in 0..r.u64()? {
            slots.push(r.u64()?);
            if r.u8()? != 1 {
                return no("earlier transactions of a slot that is not final");
            }
            for _ in 0..r.u64()? {
                let (blockhash, at) = (r.key()?, (r.u64()?).min(11) as usize);
                let held = found.entry(blockhash).or_insert_with(|| (at, HashSet::new()));
                if held.0 != at {
                    return no("earlier transactions in two ways");
                }
                for _ in 0..r.u64()? {
                    held.1.insert(r.take(20)?.try_into().unwrap());
                    if r.u32()? != 0 {
                        return no("an earlier transaction that failed, which this replay does not read");
                    }
                }
            }
        }
        r.end()?;
        let mut roots: Vec<u64> = roots.chunks(8).map(|r| Bytes::new(r).u64()).collect::<R<_>>()?;
        roots.sort_unstable();
        slots.sort_unstable();
        if roots.len() != 300 || slots != roots {
            return no("earlier transactions of other slots");
        }
        Ok(Past(found))
    }

    pub fn holds(&self, blockhash: &Key, message: &Key) -> bool {
        self.0.get(blockhash).is_some_and(|(at, held)| held.contains(&message[*at..at + 20]))
    }
}

// ---- the bank in the snapshot

pub struct Voter {
    pub key: Key,
    pub stake: u64,
    pub account: Account,
}

/// The bank before the first block.
pub struct Parent {
    pub slot: u64,
    pub hash: Key,
    signatures: u64,
    /// The newest first.
    pub blockhashes: Vec<Key>,
    lattice: Lattice,
    epoch: u64,
    stakes: Vec<Voter>,
    epoch_slots: u64,
    epoch_offset: u64,
    price: u64,
    target_price: u64,
    target_signatures: u64,
}

fn option<'a, T>(r: &mut Bytes<'a>, read: impl FnOnce(&mut Bytes<'a>) -> R<T>) -> R<Option<T>> {
    match r.u8()? {
        0 => Ok(None),
        1 => read(r).map(Some),
        _ => no("an option that is neither there nor not"),
    }
}

fn account(r: &mut Bytes) -> R<Account> {
    let (lamports, size) = (r.u64()?, r.u64()?);
    let data = r.many(size, 1)?.to_vec();
    let (owner, executable) = (r.key()?, r.u8()? != 0);
    r.u64()?;
    Ok(Account { lamports, owner, executable, data })
}

/// The one file of a snapshot that describes the bank, and the checksum that the name of the snapshot states.
fn bank_file(folder: &Path) -> R<(Vec<u8>, String)> {
    let mut names: Vec<_> = std::fs::read_dir(folder.join("parent/metadata-only")).map_err(|e| e.to_string())?.filter_map(|e| Some(e.ok()?.path())).collect();
    names.retain(|n| n.to_string_lossy().ends_with(".tar.zst"));
    let [path] = &names[..] else { return no("another number of snapshots") };
    let name = path.file_name().unwrap().to_string_lossy();
    let checksum = name.split('.').next().unwrap().split('-').nth(2).ok_or("a snapshot with another name")?.to_string();
    let raw = zstd::stream::decode_all(&file(path)?[..]).map_err(|e| e.to_string())?;
    let mut r = Bytes::new(&raw);
    while r.at < raw.len() {
        let head = r.take(512)?;
        let words = |at: std::ops::Range<usize>| String::from_utf8_lossy(&head[at]).trim_matches(|c| c == '\0' || c == ' ').to_string();
        if head[0] == 0 {
            break;
        }
        let size = u64::from_str_radix(&words(124..136), 8).map_err(|_| "a snapshot that cannot be read")?;
        let held = r.many(size, 1)?;
        r.at = r.at.next_multiple_of(512);
        let place = words(0..100);
        if let ["snapshots", a, b] = place.trim_start_matches("./").split('/').collect::<Vec<_>>()[..] {
            if a == b && a.bytes().all(|c| c.is_ascii_digit()) {
                return Ok((held.to_vec(), checksum));
            }
        }
    }
    no("a snapshot without a bank")
}

impl Parent {
    pub fn read(folder: &Path) -> R<Parent> {
        let (raw, checksum) = bank_file(folder)?;
        let r = &mut Bytes::new(&raw);
        let (last, newest) = (r.u64()?, option(r, |r| r.key())?);
        let mut hashes = BTreeMap::new();
        for _ in 0..r.u64()? {
            let (value, fee, index, _) = (r.key()?, r.u64()?, r.u64()?, r.u64()?);
            hashes.insert(index, (value, fee));
        }
        r.u64()?;
        let ancestors = r.u64()?;
        r.many(ancestors, 16)?;
        let (own, before) = (r.key()?, r.key()?);
        r.u64()?;
        let forks = (0..r.u64()?).map(|_| Ok((r.u64()?, r.u64()?))).collect::<R<Vec<_>>>()?;
        r.take(16)?;
        let signatures = r.u64()?;
        r.take(16)?;
        option(r, |r| r.u64())?;
        r.take(8 + 16 + 8 + 8 + 8)?;
        let slot = r.u64()?;
        r.take(16 + 32 + 16)?;
        let (target_price, target_signatures) = (r.u64()?, r.u64()?);
        r.take(17 + 8)?;
        r.take(8 + 33 + 8 + 17)?; // the old collector of rent
        let (epoch_slots, _, warmup, normal_epoch, normal_slot) = (r.u64()?, r.u64()?, r.u8()?, r.u64()?, r.u64()?);
        r.take(48)?;
        let skip = |r: &mut Bytes, size: usize| -> R<()> {
            let count = r.u64()?;
            r.many(count, size).map(|_| ())
        };
        for _ in 0..r.u64()? {
            r.take(40)?; // the stakes of this moment, which snapshots leave empty now
            account(r)?;
        }
        skip(r, 64)?;
        r.take(16)?;
        skip(r, 32)?;
        for size in [32, 32, 40, 8] {
            skip(r, size)?;
        }
        r.u8()?;
        for _ in 0..r.u64()? {
            r.u64()?; // where the accounts lie
            skip(r, 16)?;
        }
        r.take(16 + 64 + 40)?;
        skip(r, 8)?;
        skip(r, 40)?;
        let price = r.u64()?;
        option(r, |r| r.take(88))?;
        option(r, |r| r.key())?;
        if epoch_slots == 0 || slot < normal_slot {
            return no("a bank of another schedule");
        }
        let epoch = normal_epoch + (slot - normal_slot) / epoch_slots;
        let mut stakes = None;
        for _ in 0..r.u64()? {
            let (number, kind) = (r.u64()?, r.u32()?);
            if kind != 0 {
                return no("stakes of another version");
            }
            let voters = (0..r.u64()?).map(|_| Ok(Voter { key: r.key()?, stake: r.u64()?, account: account(r)? })).collect::<R<Vec<_>>>()?;
            if r.u64()? != 0 {
                return no("stakes with delegations");
            }
            r.take(16)?;
            skip(r, 32)?;
            let total = r.u64()?;
            for _ in 0..r.u64()? {
                r.key()?;
                skip(r, 32)?;
                r.u64()?;
            }
            skip(r, 64)?;
            if voters.iter().try_fold(0u64, |sum, v| sum.checked_add(v.stake)) != Some(total) {
                return no("stakes with another sum");
            }
            if number == epoch {
                stakes = Some(voters);
            }
        }
        let packed = option(r, |r| r.take(2048))?;
        option(r, |r| r.key())?;
        r.end()?;
        let (Some(stakes), Some(packed), Some(newest)) = (stakes, packed, newest) else { return no("a bank without its stakes, its lattice hash or its last blockhash") };
        if hashes.get(&last) != Some(&(newest, price)) || warmup != 0 {
            return no("a bank without its last blockhash");
        }
        if forks.iter().any(|f| f.0 == slot) {
            return no("a hard fork");
        }
        let mut lattice = Lattice::zero();
        lattice.0.iter_mut().zip(packed.chunks_exact(2)).for_each(|(x, r)| *x = u16::from_le_bytes([r[0], r[1]]));
        if text(blake3::hash(packed).as_bytes()) != checksum {
            return no("a lattice hash with another checksum");
        }
        if bank_hash(&before, signatures, &newest, &lattice) != own {
            return no("a bank that does not have its own hash");
        }
        let blockhashes = hashes.values().rev().map(|h| h.0).collect();
        let epoch_offset = normal_slot + (epoch - normal_epoch) * epoch_slots;
        Ok(Parent { slot, hash: own, signatures, blockhashes, lattice, epoch, stakes, epoch_slots, epoch_offset, price, target_price, target_signatures })
    }
}

/// What the list of recent blockhashes says that a signature costs, after a block with so many. The fee itself has long been fixed at 5000.
fn next_price(price: u64, target: u64, target_signatures: u64, signatures: u64) -> u64 {
    if target_signatures == 0 {
        return target;
    }
    let (least, most) = ((target / 2).max(1), 10 * target);
    let wanted = (target as u128 * signatures.min(u32::MAX as u64) as u128 / target_signatures as u128).clamp(least as u128, most as u128) as u64;
    let step = (target / 20).max(1);
    match wanted.cmp(&price) {
        std::cmp::Ordering::Equal => price,
        std::cmp::Ordering::Greater => (price + step).clamp(least, most),
        std::cmp::Ordering::Less => price.saturating_sub(step).clamp(least, most),
    }
}

fn bank_hash(before: &Key, signatures: u64, blockhash: &Key, lattice: &Lattice) -> Key {
    sha(&[&sha(&[before, &signatures.to_le_bytes(), blockhash]), &lattice.bytes()])
}

// ---- the header and the footer

fn marker(raw: &[u8], kind: u8) -> R<Bytes<'_>> {
    let mut r = Bytes::new(raw);
    if (r.u64()?, r.u16()?, r.u8()?, r.u16()? as usize + 13, r.u8()?) != (0, 1, kind, raw.len(), 1) { no("a marker of another kind") } else { Ok(r) }
}

/// The slot that the block names as its parent.
pub fn header(raw: &[u8]) -> R<u64> {
    let mut r = marker(raw, 1)?;
    let slot = r.u64()?;
    r.key()?;
    r.end()?;
    Ok(slot)
}

/// The ranks in a bitmap of version 0, one bit for each validator.
fn signers(raw: &[u8], count: usize) -> R<Vec<usize>> {
    if raw.len() < 3 || raw[0] != 0 {
        return no("a bitmap of another version");
    }
    let (bits, field) = (u16::from_le_bytes([raw[1], raw[2]]) as usize, &raw[3..]);
    let found: Vec<usize> = (0..8 * field.len()).filter(|n| field[n / 8] >> (n % 8) & 1 == 1).collect();
    if bits > count || field.len() != bits.div_ceil(8) || found.last().is_some_and(|&n| n >= bits) {
        return no("a bitmap of another length");
    }
    Ok(found)
}

type Aggregate = (Vec<u8>, Vec<u8>);

pub struct Footer {
    pub bank_hash: Key,
    time: u64,
    /// Slot, block, signature and bitmap of finalization and, unless it was fast, of notarization.
    last: Option<(u64, Key, Aggregate, Option<Aggregate>)>,
    skip: Option<(u64, Aggregate)>,
    notar: Option<(u64, Key, Aggregate)>,
}

impl Footer {
    pub fn read(raw: &[u8]) -> R<Footer> {
        fn wide(r: &mut Bytes) -> R<Aggregate> {
            let signature = r.take(96)?.to_vec();
            let size = r.u16()? as usize;
            Ok((signature, r.take(size)?.to_vec()))
        }
        fn narrow(r: &mut Bytes) -> R<Aggregate> {
            let signature = r.take(96)?.to_vec();
            let size = r.short()?;
            if size >= 1 << 14 {
                return no("a length of more than two bytes");
            }
            Ok((signature, r.take(size)?.to_vec()))
        }
        let r = &mut marker(raw, 0)?;
        let (bank_hash, time) = (r.key()?, r.u64()?);
        let words = r.u8()? as usize;
        r.take(words)?;
        let found = Footer {
            bank_hash, time,
            last: option(r, |r| Ok((r.u64()?, r.key()?, wide(r)?, option(r, wide)?)))?,
            skip: option(r, |r| Ok((r.u64()?, narrow(r)?)))?,
            notar: option(r, |r| Ok((r.u64()?, r.key()?, narrow(r)?)))?,
        };
        r.end()?;
        Ok(found)
    }

    /// What the certificates say: who signed, the message, and the signature. `shreds` is the version of the cluster, which every vote names.
    pub fn signed(&self, count: usize, shreds: u16) -> R<Vec<(Vec<usize>, Vec<u8>, Vec<u8>)>> {
        let of = |slot: u64, kind: u8| [&[kind][..], &slot.to_le_bytes(), &shreds.to_le_bytes()].concat();
        let block = |slot: u64, key: &Key| [&[1][..], &slot.to_le_bytes(), key, &shreds.to_le_bytes()].concat();
        let mut found = vec![];
        if let Some((slot, key, first, second)) = &self.last {
            match second {
                Some(second) => found.extend([(of(*slot, 2), first), (block(*slot, key), second)]),
                None => found.push((block(*slot, key), first)),
            }
        }
        if let Some((slot, both)) = &self.skip {
            found.push((of(*slot, 3), both));
        }
        if let Some((slot, key, both)) = &self.notar {
            found.push((block(*slot, key), both));
        }
        found.into_iter().map(|(message, (signature, bits))| Ok((signers(bits, count)?, message, signature.clone()))).collect()
    }
}

// ---- vote accounts

/// A vote account of version 4.
#[derive(Clone)]
struct Vote {
    /// Node, withdrawer, the two collectors, commissions and what waits for the delegators.
    fixed: Vec<u8>,
    bls: Option<[u8; 48]>,
    votes: Vec<(u8, u64, u32)>,
    root: Option<u64>,
    voters: Vec<u8>,
    credits: Vec<(u64, u64, u64)>,
    last: (u64, i64),
    size: usize,
}

impl Vote {
    /// The state in `data`, or nothing if it is not one of version 4.
    fn read(data: &[u8]) -> R<Option<Vote>> {
        if data.get(..4) != Some(&[3, 0, 0, 0]) {
            return Ok(None);
        }
        let r = &mut Bytes { raw: data, at: 4 };
        let fixed = r.take(140)?.to_vec();
        let bls = option(r, |r| Ok(r.take(48)?.try_into().unwrap()))?;
        let votes = (0..r.u64()?).map(|_| Ok((r.u8()?, r.u64()?, r.u32()?))).collect::<R<_>>()?;
        let root = option(r, |r| r.u64())?;
        let count = r.u64()?;
        let voters = r.many(count, 40)?.to_vec();
        let credits = (0..r.u64()?).map(|_| Ok((r.u64()?, r.u64()?, r.u64()?))).collect::<R<_>>()?;
        Ok(Some(Vote { fixed, bls, votes, root, voters, credits, last: (r.u64()?, r.u64()? as i64), size: data.len() }))
    }

    fn data(&self) -> R<Vec<u8>> {
        let mut raw = [&[3, 0, 0, 0][..], &self.fixed].concat();
        let number = |raw: &mut Vec<u8>, n: u64| raw.extend_from_slice(&n.to_le_bytes());
        raw.push(self.bls.is_some() as u8);
        self.bls.iter().for_each(|k| raw.extend_from_slice(k));
        number(&mut raw, self.votes.len() as u64);
        for v in &self.votes {
            raw.push(v.0);
            number(&mut raw, v.1);
            raw.extend_from_slice(&v.2.to_le_bytes());
        }
        raw.push(self.root.is_some() as u8);
        self.root.iter().for_each(|&n| number(&mut raw, n));
        number(&mut raw, self.voters.len() as u64 / 40);
        raw.extend_from_slice(&self.voters);
        number(&mut raw, self.credits.len() as u64);
        self.credits.iter().for_each(|c| [c.0, c.1, c.2].map(|n| number(&mut raw, n)).into_iter().for_each(drop));
        number(&mut raw, self.last.0);
        number(&mut raw, self.last.1 as u64);
        if raw.len() > self.size {
            return no("a vote account without room");
        }
        raw.resize(self.size, 0);
        Ok(raw)
    }

    fn voted(&mut self, slot: u64, seconds: i64) {
        let newest = slot.max(self.votes.last().map_or(0, |v| v.1)).max(self.root.unwrap_or(0));
        self.votes = vec![(0, newest, 1)];
        if seconds > self.last.1 {
            self.last = (slot, seconds);
        }
    }

    fn credit(&mut self, epoch: u64, amount: u64) -> R<()> {
        if amount == 0 {
            return Ok(());
        }
        match self.credits.last_mut() {
            Some(last) if last.0 == epoch => last.1 = last.1.saturating_add(amount),
            None => self.credits.push((epoch, amount, 0)),
            Some(&mut (last, end, first)) => {
                // Reached only in the first block of an epoch, or by a voter that was away.
                if last == u64::MAX {
                    let end = if self.credits.len() > 1 { self.credits[self.credits.len() - 2].1 } else { 0 };
                    self.credits.push((epoch, end.checked_add(amount).ok_or("too many credits")?, end));
                } else {
                    let end_now = end.checked_add(amount).ok_or("too many credits")?;
                    if end == first {
                        self.credits.pop();
                        self.credits.push((epoch, end_now, first));
                    } else {
                        self.credits.push((epoch, end_now, end));
                    }
                }
                let extra = self.credits.len().saturating_sub(64);
                self.credits.drain(..extra);
            }
        }
        Ok(())
    }
}

// ---- a block

/// A voter of the epoch, in the order in which the certificates count them.
pub struct Rank {
    key: Key,
    stake: u64,
    pub bls: [u8; 48],
}

/// Everything of the bank that is not a swap.
pub struct Chain<'a> {
    table: &'a Table,
    jobs: usize,
    state: HashMap<Key, Account>,
    pub written: BTreeSet<Key>,
    epoch: u64,
    stakes: HashMap<Key, (u64, Key)>,
    pub ranks: Vec<Rank>,
    pub limits: Limits,
    total: u64,
    pub slot: u64,
    hash: Key,
    lattice: Lattice,
    last_slot: u64,
    price: u64,
    signatures: u64,
    targets: (u64, u64),
    slot_time: u64,
    reward: (u64, u64),
    names: Names,
}

struct Names {
    slot_hashes: Key,
    recent: Key,
    clock: Key,
    nanoseconds: Key,
    history: Key,
    vote: Key,
}

fn u64_at(raw: &[u8], at: usize) -> R<u64> {
    Bytes { raw, at }.u64()
}

impl<'a> Chain<'a> {
    /// `jobs` is the number of threads for the hashes of the accounts at the end of a block.
    pub fn new(table: &'a Table, before: Parent, jobs: usize) -> R<Chain<'a>> {
        let names = Names {
            slot_hashes: known("SysvarS1otHashes111111111111111111111111111"), recent: known("SysvarRecentB1ockHashes11111111111111111111"),
            clock: known("SysvarC1ock11111111111111111111111111111111"), nanoseconds: known("GaGQ2vyb3xuUwjKiq9tQQWoqhzWYh7LbiLXvqG2sUzzG"),
            history: known("SysvarS1otHistory11111111111111111111111111"), vote: known("Vote111111111111111111111111111111111111111"),
        };
        let mut ranks = vec![];
        let (mut keys, mut nodes) = (HashMap::new(), HashMap::new());
        let mut stakes = HashMap::new();
        for v in &before.stakes {
            let state = Vote::read(&v.account.data)?;
            if let Some(state) = &state {
                stakes.insert(v.key, (v.stake, state.fixed[96..128].try_into().unwrap()));
            }
            if let Some((bls, state)) = state.and_then(|s| Some((s.bls?, s))).filter(|_| v.stake > 0) {
                *keys.entry(bls).or_insert(0) += 1;
                *nodes.entry(state.fixed[..32].to_vec()).or_insert(0) += 1;
                ranks.push((Rank { key: v.key, stake: v.stake, bls }, state.fixed[..32].to_vec()));
            }
        }
        ranks.retain(|(r, node)| keys[&r.bls] == 1 && nodes[node] == 1);
        ranks.sort_by_key(|(r, _)| (std::cmp::Reverse(r.stake), r.bls));
        let ranks: Vec<Rank> = ranks.into_iter().map(|(r, _)| r).collect();

        let feature = known("Feature111111111111111111111111111111111111");
        let mut active = HashMap::new();
        for (key, a) in table.keys.iter().zip(&table.accounts).filter(|(_, a)| a.owner == feature && a.data.first() == Some(&1)) {
            active.insert(*key, u64_at(&a.data, 1)?);
        }
        let alpenglow = known("A1pengvuM6JEcyNuTnMqepBKhwHE3N6PmUrdATGawhJS");
        for (key, wanted) in [(alpenglow, true), (known("3HcSrCTGXTUnrTueHi4DAwNuMxZSsm5xui2Ax3mgxHqf"), true), (known("BSJU9mabq6RAZb9cYsunqts1LfZ4Fp9GDAZxFWwevumX"), false)] {
            if active.contains_key(&key) != wanted {
                return Err(format!("the feature {} is not as this replay knows it", text(&key)));
            }
        }
        let times = [("iBRL5Ru", 350), ("iBRLL3k", 300), ("iBRLMc8", 250), ("iBRLjhJ", 200)];
        let slot_time = active.iter().filter(|(_, &at)| at < before.epoch_offset)
            .filter_map(|(k, _)| times.iter().find(|t| text(k).starts_with(t.0)).map(|t| t.1)).min().unwrap_or(400) * 1_000_000;

        // `slot_params.rs` of Agave 4.5.1: both limits shrink with the time of a slot, and one feature raises them by two thirds.
        let raised = if active.contains_key(&known("P1BCUMpAC7V2GRBRiJCNUgpMyWZhoqt3LKo712ePqsz")) { (100, 60) } else { (1, 1) };
        let [account, block] = [24_000_000, 60_000_000].map(|most: u64| most * (slot_time / 1_000_000) / 400 * raised.0 / raised.1);

        let place = (1..=255u8).rev().map(|bump| sha(&[b"vote_reward_account", &[bump], &alpenglow, b"ProgramDerivedAddress"]))
            .find(|k| curve25519_dalek::edwards::CompressedEdwardsY(*k).decompress().is_none()).ok_or("no address for the reward")?;
        let held = table.get(&place).ok_or("no account with the reward of this epoch")?;
        let reward = (u64_at(&held.data, 0)?, u64_at(&held.data, 8)?);
        if u64_at(&held.data, 16)? != before.epoch || reward.1 == 0 {
            return no("the reward of another epoch");
        }
        let recent = &table.get(&names.recent).ok_or("no list of recent blockhashes")?.data;
        let count = u64_at(recent, 0)?;
        let mut rows = Bytes { raw: recent, at: 8 };
        if rows.many(count, 40)?.chunks_exact(40).map(|r| &r[..32]).ne(before.blockhashes.iter().take(count as usize).map(|h| &h[..])) {
            return no("another list of recent blockhashes");
        }
        Ok(Chain {
            table, jobs, state: HashMap::new(), written: BTreeSet::new(), limits: Limits { account, block }, epoch: before.epoch, total: before.stakes.iter().map(|v| v.stake).sum(), stakes, ranks,
            slot: before.slot, hash: before.hash, lattice: before.lattice, last_slot: before.epoch_offset + before.epoch_slots, price: before.price,
            signatures: before.signatures, targets: (before.target_price, before.target_signatures), slot_time, reward, names,
        })
    }

    fn get(&self, key: &Key) -> Option<&Account> {
        self.state.get(key).or_else(|| self.table.get(key))
    }
    fn data(&self, key: &Key) -> R<Vec<u8>> {
        Ok(self.get(key).ok_or("an account of the runtime that is not there")?.data.clone())
    }

    /// The hash of the bank after `slot`. `changes` is the sum over the accounts that the swaps changed.
    pub fn finish(&mut self, slot: u64, tick: &Key, foot: &Footer, leader: &Key, signatures: u64, changes: &Lattice) -> R<Key> {
        if slot <= self.slot || slot >= self.last_slot {
            return no("a slot of another epoch, or one out of order");
        }
        let mut new: BTreeMap<Key, Account> = BTreeMap::new();
        let mut write = |chain: &Self, key: Key, data: Vec<u8>| -> R<()> {
            let old = chain.get(&key).ok_or("an account of the runtime that is not there")?;
            new.insert(key, Account { data, ..old.clone() });
            Ok(())
        };
        let list = self.data(&self.names.slot_hashes)?;
        if u64_at(&list, 0)? != 512 || list.len() < 8 + 512 * 40 {
            return no("a shorter list of slots");
        }
        write(self, self.names.slot_hashes, [&list[..8], &self.slot.to_le_bytes(), &self.hash, &list[8..list.len() - 40]].concat())?;

        let list = self.data(&self.names.recent)?;
        if u64_at(&list, 0)? != 150 || list.len() < 8 + 150 * 40 {
            return no("a shorter list of blockhashes");
        }
        (self.price, self.signatures) = (next_price(self.price, self.targets.0, self.targets.1, self.signatures), signatures);
        write(self, self.names.recent, [&list[..8], tick, &self.price.to_le_bytes(), &list[8..list.len() - 40]].concat())?;

        let before = u64_at(&self.data(&self.names.nanoseconds)?, 0)?;
        if foot.time <= before || foot.time - before > 2 * self.slot_time * (slot - self.slot) || foot.time > i64::MAX as u64 {
            return no("a time of the block that is not possible");
        }
        let clock = self.data(&self.names.clock)?;
        write(self, self.names.clock, [&slot.to_le_bytes(), Bytes { raw: &clock, at: 8 }.take(24)?, &(foot.time / 1_000_000_000).to_le_bytes()].concat())?;
        write(self, self.names.nanoseconds, foot.time.to_le_bytes().to_vec())?;
        for (key, data) in self.votes(slot, foot, leader)? {
            write(self, key, data)?;
        }
        let history = self.history(slot)?;
        write(self, self.names.history, history)?;

        // Half of the fees is gone. The other half goes to the account that the leader named before this epoch: a wallet, or its own vote account.
        let key = self.stakes.get(leader).ok_or("a leader without stake")?.1;
        let mut account = new.get(&key).or_else(|| self.get(&key)).ok_or("fees for an account that is not there")?.clone();
        if key != *leader && (account.owner != [0; 32] || !account.data.is_empty()) {
            return no("fees for an account that cannot take them");
        }
        account.lamports = account.lamports.checked_add(signatures * FEE / 2).ok_or("a balance that is too large")?;
        new.insert(key, account);

        self.lattice.add(changes);
        let new: Vec<(Key, Account)> = new.into_iter().collect();
        let differences = crate::each(new.len(), self.jobs, || (), |_, n| {
            let (key, account) = &new[n];
            let mut found = Lattice::of(key, account);
            if let Some(old) = self.get(key) {
                found.take(&Lattice::of(key, old));
            }
            Ok(found)
        })?;
        differences.iter().for_each(|d| self.lattice.add(d));
        for (key, account) in new {
            self.written.insert(key);
            self.state.insert(key, account);
        }
        self.hash = bank_hash(&self.hash, signatures, tick, &self.lattice);
        self.slot = slot;
        Ok(self.hash)
    }

    fn votes(&self, slot: u64, foot: &Footer, leader: &Key) -> R<Vec<(Key, Vec<u8>)>> {
        let total: u64 = self.ranks.iter().map(|r| r.stake).sum();
        let mut last = BTreeSet::new();
        let mut last_slot = 0;
        if let Some((at, _, first, second)) = &foot.last {
            for bits in [Some(first), second.as_ref()].into_iter().flatten().map(|a| &a.1) {
                let set = signers(bits, self.ranks.len())?;
                let stake: u64 = set.iter().map(|&n| self.ranks[n].stake).sum();
                if 100 * (stake as u128) < (if second.is_some() { 60 } else { 80 }) * total as u128 {
                    return no("a certificate with too few votes");
                }
                last.extend(set);
            }
            if *at >= slot {
                return no("a certificate for a later slot");
            }
            last_slot = *at;
        }
        let mut rewarded = BTreeSet::new();
        for (at, bits) in [foot.skip.as_ref().map(|s| (s.0, &s.1 .1)), foot.notar.as_ref().map(|n| (n.0, &n.2 .1))].into_iter().flatten() {
            if at + REWARD_DISTANCE != slot {
                return no("a reward for another slot");
            }
            rewarded.extend(signers(bits, self.ranks.len())?);
        }
        // The slots after `at`, up to this one and with it.
        let second = |at: u64| (foot.time as i64 - ((slot - at) * self.slot_time) as i64).div_euclid(1_000_000_000);
        let read = |key: &Key| match self.get(key) {
            Some(a) if a.owner == self.names.vote => Vote::read(&a.data),
            _ => Ok(None),
        };
        let (mut changed, mut for_leader) = (BTreeMap::new(), 0u64);
        for &n in rewarded.union(&last) {
            let rank = &self.ranks[n];
            let Some(mut v) = read(&rank.key)? else { continue };
            if rewarded.contains(&n) {
                v.voted(slot - REWARD_DISTANCE, second(slot - REWARD_DISTANCE));
                let whole = (self.reward.0 as u128 * rank.stake as u128 / (self.reward.1 as u128 * self.total as u128)) as u64;
                v.credit(self.epoch, whole / 2)?;
                for_leader += whole - whole / 2;
            }
            if last.contains(&n) {
                v.root = Some(last_slot.max(v.root.unwrap_or(0)));
                v.voted(last_slot, second(last_slot));
            }
            changed.insert(rank.key, v);
        }
        if for_leader > 0 {
            let v = match changed.remove(leader) {
                Some(v) => Some(v),
                None => read(leader)?,
            };
            if let Some(mut v) = v {
                v.credit(self.epoch, for_leader)?;
                changed.insert(*leader, v);
            }
        }
        changed.into_iter().map(|(key, v)| Ok((key, v.data()?))).collect()
    }

    fn history(&self, slot: u64) -> R<Vec<u8>> {
        let mut data = self.data(&self.names.history)?;
        let mut r = Bytes::new(&data);
        let (tag, blocks) = (r.u8()?, r.u64()?);
        r.many(blocks, 8)?;
        let (bits, following) = (r.u64()?, r.u64()?);
        if (tag, blocks, bits) != (1, 1 << 14, 1 << 20) || slot < following || slot - following >= bits {
            return no("another history of slots");
        }
        for n in following..=slot {
            let (at, bit) = (9 + (n % bits / 8) as usize, 1u8 << (n % 8));
            data[at] = if n == slot { data[at] | bit } else { data[at] & !bit };
        }
        let end = 17 + 8 * blocks as usize;
        data[end..end + 8].copy_from_slice(&(slot + 1).to_le_bytes());
        Ok(data)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A list of 300 slots in which the last one holds one transaction, and `after` stands behind its hash.
    fn list(at: u64, after: u32) -> (Vec<u8>, Vec<u8>) {
        let (mut raw, roots) = (300u64.to_le_bytes().to_vec(), (0..300u64).flat_map(|n| (500 - n).to_le_bytes()).collect());
        for slot in 201..=500u64 {
            raw.extend([&slot.to_le_bytes()[..], &[1], &((slot == 500) as u64).to_le_bytes()].concat());
        }
        raw.extend([&[7; 32][..], &at.to_le_bytes(), &1u64.to_le_bytes(), &std::array::from_fn::<u8, 20, _>(|n| n as u8 + 3), &after.to_le_bytes()].concat());
        (raw, roots)
    }

    #[test]
    fn an_earlier_transaction_is_found_by_its_blockhash_and_20_bytes_of_its_hash() {
        let (raw, roots) = list(3, 0);
        let (past, hash) = (Past::of(&raw, &roots).unwrap(), std::array::from_fn(|n| n as u8));
        assert!(past.holds(&[7; 32], &hash));
        assert!(!past.holds(&[8; 32], &hash));
        for n in 0..32 {
            let mut other = hash;
            other[n] ^= 1;
            assert_eq!(past.holds(&[7; 32], &other), !(3..23).contains(&n));
        }
    }

    #[test]
    fn a_wrong_list_of_earlier_transactions_is_refused() {
        let (raw, roots) = list(0, 0);
        assert!(Past::of(&raw, &roots).is_ok());
        assert!(Past::of(&raw[..raw.len() - 1], &roots).is_err());
        assert!(Past::of(&[&raw[..], &[0]].concat(), &roots).is_err());
        assert!(Past::of(&raw, &roots[8..]).is_err());
        assert!(Past::of(&list(0, 1).0, &roots).is_err());
        let mut open = raw.clone();
        open[16] = 0;
        assert!(Past::of(&open, &roots).is_err());
    }
}
