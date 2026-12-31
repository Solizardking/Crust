//! Crust replays the blocks of a Fang window in compiled code: every signature, every swap in order, and the hash of the bank after each block.
//!
//!     crust-fang-replay CORPUS [--jobs N] [--blocks N] [--out FILE] [--plain-signatures] [--one-by-one]
//!
//! `--plain-signatures` leaves all signatures to `ed25519-dalek`, one after another. The answers are the same.
//!
//! `--one-by-one` finishes a block, up to the comparison of the hash of its bank, before it unpacks the next one. Without it every step goes over
//! all blocks at once, which is only possible because the blocks are all there.
//!
//! What the blocks and `slots.idx` claim about a hash or a number of units is compared, never used. No keys, no network, no consensus: this is
//! no validator.
mod bank;
mod corpus;
mod sig;
mod state;
mod vm;

use blst::min_pk::{AggregatePublicKey, PublicKey, Signature as Aggregate};
use corpus::{no, text, R};
use serde_json::json;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::Instant;

/// Does `work` for 0 to `count` on `jobs` threads. Of all errors it returns that of the lowest number, whatever the threads do.
fn each<S, T: Send>(count: usize, jobs: usize, start: impl Fn() -> S + Sync, work: impl Fn(&mut S, usize) -> R<T> + Sync) -> R<Vec<T>> {
    let (next, stop) = (AtomicUsize::new(0), AtomicBool::new(false));
    let found: Mutex<Vec<Option<R<T>>>> = Mutex::new((0..count).map(|_| None).collect());
    std::thread::scope(|scope| {
        for _ in 0..jobs.min(count) {
            scope.spawn(|| {
                let mut own = start();
                while !stop.load(Ordering::Relaxed) {
                    let n = next.fetch_add(1, Ordering::Relaxed);
                    if n >= count {
                        break;
                    }
                    let done = work(&mut own, n);
                    stop.fetch_or(done.is_err(), Ordering::Relaxed);
                    found.lock().unwrap()[n] = Some(done);
                }
            });
        }
    });
    let mut all = vec![];
    for one in found.into_inner().unwrap() {
        all.push(one.ok_or("work that was not done")??);
    }
    Ok(all)
}

const DST: &[u8] = b"BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_";

/// `keys` are those of all voters; one that is no good key is only a problem for a certificate that names it.
fn check_certificate(keys: &[Option<PublicKey>], who: &[usize], message: &[u8], signature: &[u8]) -> R<()> {
    let why = "a certificate with a wrong signature";
    let keys: Vec<&PublicKey> = who.iter().map(|&n| keys[n].as_ref()).collect::<Option<_>>().ok_or(why)?;
    let sum = AggregatePublicKey::aggregate(&keys, false).map_err(|_| why)?.to_public_key();
    let signature = Aggregate::sig_validate(signature, true).map_err(|_| why)?;
    if signature.verify(true, message, DST, &[], &sum, true) == blst::BLST_ERROR::BLST_SUCCESS { Ok(()) } else { no(why) }
}

struct Options {
    corpus: PathBuf,
    jobs: usize,
    blocks: usize,
    out: Option<PathBuf>,
    plain: bool,
    alone: bool,
}

type Certificate = (Vec<usize>, Vec<u8>, Vec<u8>);

/// What every way to replay needs, and what it found so far.
struct Replay<'a> {
    o: &'a Options,
    window: &'a corpus::Window,
    table: &'a corpus::Table,
    programs: &'a bank::Programs,
    past: &'a state::Past,
    hashes: &'a [corpus::Key],
    shreds: u16,
    chain: state::Chain<'a>,
    tick: corpus::Key,
    found: Vec<serde_json::Value>,
    right: bool,
    certificates: usize,
    again: u64,
}

impl<'a> Replay<'a> {
    fn rows(&self) -> &'a [corpus::Row] {
        &self.window.rows[..self.window.rows.len().min(self.o.blocks)]
    }
    fn workers(&self, jobs: usize) -> Vec<Mutex<bank::Worker<'a>>> {
        (0..jobs).map(|job| Mutex::new(bank::Worker::new(self.table, self.programs, self.past, self.chain.limits, self.hashes, job, jobs))).collect()
    }
    fn keys(&self) -> R<Vec<Option<PublicKey>>> {
        each(self.chain.ranks.len(), self.o.jobs, || (), |_, n| Ok(PublicKey::key_validate(&self.chain.ranks[n].bls).ok()))
    }
    fn parent(&self, row: &corpus::Row, block: &corpus::Block) -> R<()> {
        if state::header(&block.raw[block.header.clone()])? != self.chain.slot || row.parent != self.chain.slot { no("a block with another parent") } else { Ok(()) }
    }

    /// Adds up what the workers found in a block, and compares the hash of the bank. False if it is another one.
    fn close(&mut self, row: &corpus::Row, block: &corpus::Block, foot: &state::Footer, parts: &[bank::Done]) -> R<bool> {
        let mut changes = bank::Lattice::zero();
        let (mut swaps, mut signatures, mut units, mut cost) = (0, 0, 0, 0);
        for done in parts {
            changes.add(&done.changes);
            (swaps, signatures, units, cost) = (swaps + done.swaps, signatures + done.signatures, units + done.units, cost + done.cost);
        }
        if swaps != block.transactions.len() as u64 {
            return no("a swap that no worker ran");
        }
        if cost > self.chain.limits.block {
            return no("a block that costs more than a block may");
        }
        let own = self.chain.finish(row.slot, &self.tick, foot, &row.vote, signatures, &changes)?;
        let same = own == foot.bank_hash;
        self.right &= same && units == row.units && self.tick == row.blockhash;
        self.found.push(json!({"slot": row.slot, "bank_hash": text(&own), "footer_bank_hash": text(&foot.bank_hash), "units": units, "cost": cost,
                               "costliest_account": parts.iter().map(|p| p.costliest).max(),
                               "recorded_units": row.units, "swaps": swaps, "signatures": signatures, "blockhash_matches": self.tick == row.blockhash}));
        Ok(same)
    }

    /// Each step over all blocks before the next step.
    fn together(&mut self, mark: &mut impl FnMut(&'static str)) -> R<Vec<bank::Part>> {
        let (o, rows) = (self.o, self.rows());
        let blocks = each(rows.len(), o.jobs, || (self.window.unpacker(), sig::Checker::new(!o.plain)), |(unpacker, signatures), n| {
            let block = corpus::read(self.window.raw(&rows[n], unpacker.as_mut().map_err(|e| e.clone())?)?)?;
            signatures.check(&block)?;
            let named = bank::Named::read(self.table, self.programs, &block.raw, &block.transactions)?;
            Ok((block, named, std::mem::take(&mut signatures.asked_again)))
        })?;
        self.again = blocks.iter().map(|b| b.2).sum();
        mark("signatures checked");

        let feet = blocks.iter().map(|(b, ..)| state::Footer::read(&b.raw[b.footer.clone()])).collect::<R<Vec<_>>>()?;
        let mut certificates: Vec<Certificate> = vec![];
        for foot in &feet {
            certificates.extend(foot.signed(self.chain.ranks.len(), self.shreds)?);
        }
        self.certificates = certificates.len();
        let keys = self.keys()?;
        each(certificates.len(), o.jobs, || (), |_, n| {
            let (who, message, signature) = &certificates[n];
            check_certificate(&keys, who, message, signature)
        })?;
        mark("certificates checked");

        let workers = self.workers(o.jobs);
        let mut parts: Vec<_> = each(o.jobs, o.jobs, || (), |_, job| {
            let mut worker = workers[job].lock().unwrap();
            blocks.iter().map(|(block, named, _)| worker.run(block, named)).collect::<R<Vec<_>>>()
        })?.into_iter().map(Vec::into_iter).collect();
        mark("swaps done");

        for ((row, (block, ..)), foot) in rows.iter().zip(&blocks).zip(&feet) {
            self.tick = corpus::check_chain(block, self.tick)?;
            self.parent(row, block)?;
            let parts: Vec<_> = parts.iter_mut().map(|p| p.next().unwrap()).collect();
            if !self.close(row, block, foot, &parts)? {
                break;
            }
        }
        Ok(workers.into_iter().map(|w| w.into_inner().unwrap().end()).collect())
    }

    /// One block after another. Nothing of a block is unpacked before the hash of the bank before it is compared.
    fn one_by_one(&mut self, mark: &mut impl FnMut(&'static str)) -> R<Vec<bank::Part>> {
        const PIECES: usize = 4;                                                       // for each thread, so that no thread waits long for another
        let (o, count, keys) = (self.o, self.o.jobs * PIECES, self.keys()?);
        let (workers, mut unpacker) = (self.workers(count), self.window.unpacker()?);
        let checkers: Vec<_> = (0..count).map(|_| Mutex::new(sig::Checker::new(!o.plain))).collect();
        for row in self.rows() {
            let mut block = corpus::parts(self.window.raw(row, &mut unpacker)?)?;
            self.parent(row, &block)?;
            let foot = state::Footer::read(&block.raw[block.footer.clone()])?;
            let certificates = foot.signed(self.chain.ranks.len(), self.shreds)?;
            self.certificates += certificates.len();

            let size = block.entries.len().div_ceil(count).max(1);
            let pieces = each(block.entries.len().div_ceil(size), o.jobs, || (), |_, n| {
                let entries = &block.entries[n * size..((n + 1) * size).min(block.entries.len())];
                let trees: Vec<_> = entries.iter().map(|e| corpus::tree(&block.raw, &block.transactions[e.holds.clone()])).collect();
                let all = entries[0].holds.start..entries[entries.len() - 1].holds.end;
                Ok((trees, bank::Named::read(self.table, self.programs, &block.raw, &block.transactions[all])?))
            })?;
            let (trees, named): (Vec<_>, Vec<_>) = pieces.into_iter().unzip();
            block.entries.iter_mut().zip(trees.into_iter().flatten()).for_each(|(e, tree)| e.tree = tree);
            let (named, tick) = (bank::Named::join(named), self.tick);

            // The order in which a mistake is named; which thread does what does not matter. Any mistake ends the replay, so swaps may run already.
            let first = 1 + certificates.len();
            let done = each(first + 2 * count, o.jobs, || (), |_, n| {
                if n == 0 {
                    corpus::check_chain(&block, tick)?;
                } else if n < first {
                    let (who, message, signature) = &certificates[n - 1];
                    check_certificate(&keys, who, message, signature)?;
                } else if n < first + count {
                    checkers[n - first].lock().unwrap().check_part(&block, n - first, count)?;
                } else {
                    return workers[n - first - count].lock().unwrap().run(&block, &named).map(Some);
                }
                Ok(None)
            })?;
            self.tick = block.tick;
            if !self.close(row, &block, &foot, &done.into_iter().flatten().collect::<Vec<_>>())? {
                break;
            }
        }
        self.again = checkers.iter().map(|c| c.lock().unwrap().asked_again).sum();
        mark("all blocks, one by one");
        Ok(workers.into_iter().map(|w| w.into_inner().unwrap().end()).collect())
    }
}

fn replay(o: &Options, times: &mut Vec<(&'static str, f64)>, again: &mut u64) -> R<serde_json::Value> {
    let begin = Instant::now();
    let mut mark = |what| times.push((what, begin.elapsed().as_secs_f64()));
    let (before, table, past, window) = std::thread::scope(|s| {
        let (a, b, c) = (s.spawn(|| state::Parent::read(&o.corpus)), s.spawn(|| corpus::Table::read(&o.corpus)), s.spawn(|| state::Past::read(&o.corpus)));
        (a.join().unwrap(), b.join().unwrap(), c.join().unwrap(), corpus::Window::read(&o.corpus))
    });
    let (before, table, past, window) = (before?, table?, past?, window?);
    let about: serde_json::Value = serde_json::from_slice(&corpus::file(&window.folder.join("window.json"))?).map_err(|e| e.to_string())?;
    if before.slot != window.parent.slot || about["parent"]["bank_hash"].as_str() != Some(&text(&before.hash)) {
        return no("the bank of another slot");
    }
    let shreds = about["shred_version"].as_u64().and_then(|n| u16::try_from(n).ok()).ok_or("no version of the cluster")?;
    let programs = bank::Programs::read(&table)?;
    let hashes = before.blockhashes.clone();
    let mut replay = Replay {
        o, window: &window, table: &table, programs: &programs, past: &past, hashes: &hashes, shreds, chain: state::Chain::new(&table, before, o.jobs)?,
        tick: hashes[0], found: vec![], right: true, certificates: 0, again: 0,
    };
    mark("state read");
    let parts = if o.alone { replay.one_by_one(&mut mark) } else { replay.together(&mut mark) };
    *again = replay.again;
    let parts = parts?;

    // No account that one worker wrote may have been named by another one; then the result is that of one long run in order.
    for n in 0..table.keys.len() {
        if parts.iter().any(|p| p.wrote[n]) && parts.iter().filter(|p| p.named[n]).count() > 1 {
            return no("two workers with the same account");
        }
    }
    for key in &replay.chain.written {
        if table.places.get(key).is_some_and(|&n| parts.iter().any(|p| p.named[n as usize])) {
            return no("an account that both a swap and the end of a block use");
        }
    }
    let whole = replay.right && replay.found.len() == window.rows.len();
    let books = if whole { Some(bank::books(&String::from_utf8_lossy(&corpus::file(&window.folder.join("books.txt"))?), &table, &parts)?) } else { None };
    mark("hashes compared");
    let limits = replay.chain.limits;
    Ok(json!({"blocks": replay.found, "certificates": replay.certificates, "accounts_in_books": books, "all_agree": replay.right,
              "most_cost_of_a_block": limits.block, "most_cost_of_an_account": limits.account}))
}

fn main() {
    let mut o = Options { corpus: PathBuf::new(), jobs: 4, blocks: usize::MAX, out: None, plain: false, alone: false };
    let mut words = std::env::args().skip(1);
    while let Some(word) = words.next() {
        let mut value = || words.next().unwrap_or_else(|| panic!("{word} needs a value"));
        match &word[..] {
            "--jobs" => o.jobs = value().parse::<usize>().expect("a number").clamp(1, 256),
            "--blocks" => o.blocks = value().parse().expect("a number"),
            "--out" => o.out = Some(value().into()),
            "--plain-signatures" => o.plain = true,
            "--one-by-one" => o.alone = true,
            _ => o.corpus = word.into(),
        }
    }
    let begin = Instant::now();
    let (mut times, mut again) = (vec![], 0);
    let found = replay(&o, &mut times, &mut again);
    let seconds = begin.elapsed().as_secs_f64();
    let result = found.unwrap_or_else(|why| json!({"refused": why, "all_agree": false}));
    let good = result["all_agree"] == true;
    if let Some(out) = &o.out {
        let all = json!({"result": result, "jobs": o.jobs, "one_by_one": o.alone, "eight_lanes": !o.plain && sig::can(), "signatures_asked_again": again, "seconds": seconds, "seconds_until": times.iter().map(|(what, at)| json!([what, at])).collect::<Vec<_>>()});
        std::fs::write(out, serde_json::to_string_pretty(&all).unwrap() + "\n").expect("the file of --out");
    }
    for (what, at) in &times {
        println!("{at:8.3} s  {what}");
    }
    match result["refused"].as_str() {
        Some(why) => println!("refused: {why}"),
        None => println!("{} blocks in {seconds:.3} s: {}", result["blocks"].as_array().map_or(0, |b| b.len()), if good { "all agree" } else { "NOT THE SAME" }),
    }
    std::process::exit(!good as i32);
}
