//! Reads the recorded state and the blocks of a Fang window. The rules are those of `crust_corpus.py`; every byte is untrusted.
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};
use std::path::{Path, PathBuf};

/// Why a block is not valid, or not one that this replay can judge. Every such answer ends the replay.
pub type R<T> = Result<T, String>;
pub type Key = [u8; 32];

pub fn no<T>(why: &str) -> R<T> {
    Err(why.to_string())
}

pub fn text(key: &Key) -> String {
    bs58::encode(key).into_string()
}

/// An address that this program knows by name.
pub fn known(name: &str) -> Key {
    bs58::decode(name).into_vec().expect("an address").try_into().expect("32 bytes")
}

pub fn sha(parts: &[&[u8]]) -> Key {
    let mut h = Sha256::new();
    parts.iter().for_each(|p| h.update(p));
    h.finalize().into()
}

/// A place in bytes that are read from front to back.
pub struct Bytes<'a> {
    pub raw: &'a [u8],
    pub at: usize,
}

impl<'a> Bytes<'a> {
    pub fn new(raw: &'a [u8]) -> Self {
        Bytes { raw, at: 0 }
    }
    pub fn take(&mut self, size: usize) -> R<&'a [u8]> {
        match self.at.checked_add(size).and_then(|end| self.raw.get(self.at..end)) {
            Some(found) => {
                self.at += size;
                Ok(found)
            }
            None => no("bytes that end too early"),
        }
    }
    /// `count` things of `size` bytes each.
    pub fn many(&mut self, count: u64, size: usize) -> R<&'a [u8]> {
        self.take(usize::try_from(count).ok().and_then(|n| n.checked_mul(size)).ok_or("a list that is too long")?)
    }
    pub fn u8(&mut self) -> R<u8> {
        Ok(self.take(1)?[0])
    }
    pub fn u16(&mut self) -> R<u16> {
        Ok(u16::from_le_bytes(self.take(2)?.try_into().unwrap()))
    }
    pub fn u32(&mut self) -> R<u32> {
        Ok(u32::from_le_bytes(self.take(4)?.try_into().unwrap()))
    }
    pub fn u64(&mut self) -> R<u64> {
        Ok(u64::from_le_bytes(self.take(8)?.try_into().unwrap()))
    }
    pub fn key(&mut self) -> R<Key> {
        Ok(self.take(32)?.try_into().unwrap())
    }
    /// A length of one to three bytes, in its only form.
    pub fn short(&mut self) -> R<usize> {
        let mut value = 0;
        for shift in [0, 7, 14] {
            let b = self.u8()? as usize;
            value |= (b & 127) << shift;
            if b & 128 == 0 {
                return if value > 65535 || shift > 0 && b == 0 { no("a wrong length") } else { Ok(value) };
            }
        }
        no("a wrong length")
    }
    pub fn end(&self) -> R<()> {
        if self.at == self.raw.len() { Ok(()) } else { no("bytes after the last value") }
    }
}

/// Addresses are hashes or keys already, so eight of their bytes are enough here.
#[derive(Default)]
pub struct ByKey(u64);
impl Hasher for ByKey {
    fn write(&mut self, raw: &[u8]) {
        if let Some(part) = raw.get(8..16) {
            self.0 ^= u64::from_le_bytes(part.try_into().unwrap()).wrapping_mul(0x9e37_79b9_7f4a_7c15);
        }
    }
    fn write_usize(&mut self, _: usize) {}
    fn finish(&self) -> u64 {
        self.0 ^ self.0 >> 32
    }
}
pub type Places = HashMap<Key, u32, BuildHasherDefault<ByKey>>;

#[derive(Clone, PartialEq)]
pub struct Account {
    pub lamports: u64,
    pub owner: Key,
    pub executable: bool,
    pub data: Vec<u8>,
}

/// Every account that exists before the first block. Its place in the list is its number from here on.
pub struct Table {
    pub keys: Vec<Key>,
    pub accounts: Vec<Account>,
    pub places: Places,
}

impl Table {
    pub fn read(folder: &Path) -> R<Table> {
        let (index, data) = (file(&folder.join("accounts.idx"))?, file(&folder.join("accounts.bin"))?);
        let (mut keys, mut accounts, mut places) = (vec![], vec![], Places::default());
        if index.len() % 104 != 0 {
            return no("a list of accounts of another length");
        }
        for row in index.chunks_exact(104) {
            let mut r = Bytes::new(row);
            let (key, owner, lamports, _, place, size) = (r.key()?, r.key()?, r.u64()?, r.u64()?, r.u64()?, r.u32()?);
            let (executable, present) = (r.u8()? != 0, r.u8()? != 0);
            if present {
                let mut held = Bytes { raw: &data, at: place as usize };
                if places.insert(key, keys.len() as u32).is_some() {
                    return no("an account that stands there twice");
                }
                keys.push(key);
                accounts.push(Account { lamports, owner, executable, data: held.take(size as usize)?.to_vec() });
            }
        }
        Ok(Table { keys, accounts, places })
    }
    pub fn get(&self, key: &Key) -> Option<&Account> {
        self.places.get(key).map(|&n| &self.accounts[n as usize])
    }
}

pub fn file(path: &Path) -> R<Vec<u8>> {
    std::fs::read(path).map_err(|e| format!("{}: {e}", path.display()))
}

/// What `slots.idx` says about a slot. Only the place of the block and the leader are used; the rest is compared.
#[derive(Clone)]
pub struct Row {
    pub slot: u64,
    pub parent: u64,
    pub flags: u32,
    pub place: u64,
    pub length: u64,
    pub units: u64,
    pub vote: Key,
    pub blockhash: Key,
    pub unpacked: u64,
}

pub struct Window {
    pub folder: PathBuf,
    pub parent: Row,
    pub rows: Vec<Row>,
    blocks: Vec<u8>,
    dictionary: Vec<u8>,
}

impl Window {
    pub fn read(folder: &Path) -> R<Window> {
        let raw = file(&folder.join("slots.idx"))?;
        if raw.is_empty() || raw.len() % 384 != 0 {
            return no("a list of slots of another length");
        }
        let mut rows = vec![];
        for r in raw.chunks_exact(384) {
            let u64_at = |at: usize| u64::from_le_bytes(r[at..at + 8].try_into().unwrap());
            let key_at = |at: usize| -> Key { r[at..at + 32].try_into().unwrap() };
            rows.push(Row {
                slot: u64_at(0), parent: u64_at(8), flags: u64_at(16) as u32, place: u64_at(24), length: u64_at(32), units: u64_at(64),
                vote: key_at(128), blockhash: key_at(256), unpacked: u64_at(296),
            });
        }
        let parent = rows.remove(0);
        rows.retain(|r| r.flags & 1 == 0);
        let words = folder.join("blocks.dict");
        let dictionary = if words.exists() { file(&words)? } else { vec![] };
        Ok(Window { folder: folder.into(), parent, rows, blocks: file(&folder.join("blocks.bin"))?, dictionary })
    }

    pub fn unpacker(&self) -> R<zstd::bulk::Decompressor<'static>> {
        zstd::bulk::Decompressor::with_dictionary(&self.dictionary).map_err(|e| e.to_string())
    }

    /// The unpacked bytes of a block.
    pub fn raw(&self, row: &Row, unpacker: &mut zstd::bulk::Decompressor) -> R<Vec<u8>> {
        if row.unpacked > 1 << 28 {
            return no("a block that is too large");
        }
        let packed = Bytes { raw: &self.blocks, at: row.place as usize }.take(row.length as usize)?;
        let raw = unpacker.decompress(packed, row.unpacked as usize).map_err(|e| format!("a block that cannot be unpacked: {e}"))?;
        if raw.len() as u64 != row.unpacked { no("a block of another length") } else { Ok(raw) }
    }
}

pub type Span = std::ops::Range<usize>;

/// An instruction: the number of its program among the keys, and where its accounts and its data are.
#[derive(Clone)]
pub struct Instruction {
    pub program: u8,
    pub accounts: Span,
    pub data: Span,
}

/// A legacy transaction. All places are places in the block.
pub struct Transaction {
    pub signatures: usize,
    pub message: Span,
    pub keys: usize,
    pub count: usize,
    pub signers: usize,
    pub readonly_signers: usize,
    pub readonly_others: usize,
    pub blockhash: usize,
    pub instructions: Vec<Instruction>,
}

impl Transaction {
    pub fn writable(&self, n: usize) -> bool {
        if n < self.signers { n < self.signers - self.readonly_signers } else { n < self.count - self.readonly_others }
    }
    pub fn key<'a>(&self, raw: &'a [u8], n: usize) -> &'a Key {
        raw[self.keys + 32 * n..][..32].try_into().unwrap()
    }

    pub fn read(r: &mut Bytes) -> R<Transaction> {
        let start = r.at;
        let count = r.short()?;
        let signatures = r.at;
        r.many(count as u64, 64)?;
        let message = r.at;
        let signers = r.u8()? as usize;
        if signers & 128 != 0 {
            return no("a transaction that is not a legacy one");
        }
        let (readonly_signers, readonly_others) = (r.u8()? as usize, r.u8()? as usize);
        let named = r.short()?;
        let keys = r.at;
        r.many(named as u64, 32)?;
        let blockhash = r.at;
        r.take(32)?;
        let mut instructions = vec![];
        for _ in 0..r.short()? {
            let program = r.u8()?;
            let mut part = || -> R<Span> {
                let size = r.short()?;
                r.take(size)?;
                Ok(r.at - size..r.at)
            };
            instructions.push(Instruction { program, accounts: part()?, data: part()? });
        }
        if count != signers || signers == 0 || signers > named || readonly_signers >= signers || signers + readonly_others > named {
            return no("numbers of accounts that do not fit");
        }
        if instructions.iter().any(|i| i.program == 0 || i.program as usize >= named || r.raw[i.accounts.clone()].iter().any(|&a| a as usize >= named)) {
            return no("an account that is not there");
        }
        if r.at - start > 1232 {
            return no("a transaction that is too long");
        }
        Ok(Transaction { signatures, message: message..r.at, keys, count: named, signers, readonly_signers, readonly_others, blockhash, instructions })
    }
}

/// An entry: its hash, the hash over its signatures, and which transactions it holds.
pub struct Entry {
    pub hash: Key,
    pub tree: Key,
    pub holds: Span,
}

pub struct Block {
    pub raw: Vec<u8>,
    pub header: Span,
    pub entries: Vec<Entry>,
    pub transactions: Vec<Transaction>,
    pub footer: Span,
    pub tick: Key,
}

/// The hash over the signatures of an entry. The last one of a row without a partner stands twice.
pub fn tree(raw: &[u8], transactions: &[Transaction]) -> Key {
    let mut level: Vec<Key> = transactions.iter().flat_map(|t| (0..t.signers).map(|n| sha(&[&[0], &raw[t.signatures + 64 * n..][..64]]))).collect();
    while level.len() > 1 {
        level = level.chunks(2).map(|c| sha(&[&[1], &c[0], c.last().unwrap()])).collect();
    }
    level[0]
}

/// The entries of one part, added to the lists of the block, still without the hash over their signatures.
fn batch(raw: &[u8], part: Span, entries: &mut Vec<Entry>, transactions: &mut Vec<Transaction>) -> R<()> {
    let mut r = Bytes { raw: &raw[..part.end], at: part.start };
    for _ in 0..r.u64()? {
        if r.u64()? != 1 {
            return no("an entry with another number of hashes");
        }
        let (hash, count, first) = (r.key()?, r.u64()?, transactions.len());
        for _ in 0..count {
            transactions.push(Transaction::read(&mut r)?);
        }
        if count == 0 {
            return no("ticks at another place");
        }
        entries.push(Entry { hash, tree: [0; 32], holds: first..transactions.len() });
    }
    r.end()
}

pub fn read(raw: Vec<u8>) -> R<Block> {
    let mut block = parts(raw)?;
    for entry in &mut block.entries {
        entry.tree = tree(&block.raw, &block.transactions[entry.holds.clone()]);
    }
    Ok(block)
}

/// A block whose entries still need the hash over their signatures.
pub fn parts(raw: Vec<u8>) -> R<Block> {
    let mut r = Bytes::new(&raw);
    let count = r.u32()? as usize;
    if !(3..=1 << 16).contains(&count) {
        return no("a block with another number of parts");
    }
    let lengths: Vec<usize> = (0..count).map(|_| r.u32().map(|n| n as usize)).collect::<R<_>>()?;
    r.at = r.at.next_multiple_of(8);
    let mut parts = vec![];
    for length in lengths {
        r.take(length)?;
        parts.push(r.at - length..r.at);
    }
    r.end()?;
    let (tick, footer, header) = (parts.pop().unwrap(), parts.pop().unwrap(), parts.remove(0));
    for marker in [&header, &footer] {
        if raw[marker.clone()].get(..8) != Some(&[0; 8]) {
            return no("a block without a header or a footer");
        }
    }
    let (mut entries, mut transactions) = (vec![], vec![]);
    for part in parts {
        batch(&raw, part, &mut entries, &mut transactions)?;
    }
    // The tick: one entry, one hash, no transactions.
    let mut r = Bytes::new(&raw[tick]);
    if (r.u64()?, r.u64()?) != (1, 1) {
        return no("ticks at another place");
    }
    let hash = r.key()?;
    if r.u64()? != 0 {
        return no("ticks at another place");
    }
    r.end()?;
    Ok(Block { header, entries, transactions, footer, tick: hash, raw })
}

/// Every entry hangs on the one before it. The hash of the tick is the blockhash of this block.
pub fn check_chain(block: &Block, mut before: Key) -> R<Key> {
    for (n, entry) in block.entries.iter().enumerate() {
        before = sha(&[&before, &entry.tree]);
        if before != entry.hash {
            return Err(format!("the hash of entry {n}"));
        }
    }
    if sha(&[&before]) != block.tick { no("the hash of the tick") } else { Ok(block.tick) }
}
