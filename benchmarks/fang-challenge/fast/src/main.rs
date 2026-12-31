//! Crust replays the blocks of a Fang window in compiled code: every signature, every swap in order, and the hash of the bank after each block.
//!
//!     crust-fang-replay CORPUS [--jobs N] [--blocks N] [--out FILE]
//!
//! What the blocks and `slots.idx` claim about a hash or a number of units is compared, never used. No keys, no network. The program needs
//! the whole window before it starts, so it is no validator.
mod bank;
mod corpus;
mod state;
mod vm;

use blst::min_pk::{AggregatePublicKey, PublicKey, Signature as Aggregate};
use corpus::{no, text, Key, R};
use ed25519_dalek::{Signature, VerifyingKey};
use serde_json::json;
use std::collections::HashMap;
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

/// Every signature of every transaction, with the strict rule of Agave. A key that comes back is only unpacked once.
fn check_signatures(block: &corpus::Block, keys: &mut HashMap<Key, VerifyingKey>) -> R<()> {
    for tx in &block.transactions {
        let message = &block.raw[tx.message.clone()];
        for n in 0..tx.signers {
            let raw = tx.key(&block.raw, n);
            let key = match keys.get(raw) {
                Some(key) => *key,
                None => {
                    let key = VerifyingKey::from_bytes(raw).map_err(|_| "a wrong signature")?;
                    keys.insert(*raw, key);
                    key
                }
            };
            let signature = Signature::from_bytes(block.raw[tx.signatures + 64 * n..][..64].try_into().unwrap());
            key.verify_strict(message, &signature).map_err(|_| "a wrong signature")?;
        }
    }
    Ok(())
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
}

fn replay(o: &Options, times: &mut Vec<(&'static str, f64)>) -> R<serde_json::Value> {
    let begin = Instant::now();
    let mut mark = |what| times.push((what, begin.elapsed().as_secs_f64()));
    let (before, table, window) = std::thread::scope(|s| {
        let (a, b) = (s.spawn(|| state::Parent::read(&o.corpus)), s.spawn(|| corpus::Table::read(&o.corpus)));
        (a.join().unwrap(), b.join().unwrap(), corpus::Window::read(&o.corpus))
    });
    let (before, table, window) = (before?, table?, window?);
    let about: serde_json::Value = serde_json::from_slice(&corpus::file(&window.folder.join("window.json"))?).map_err(|e| e.to_string())?;
    if before.slot != window.parent.slot || about["parent"]["bank_hash"].as_str() != Some(&text(&before.hash)) {
        return no("the bank of another slot");
    }
    let shreds = about["shred_version"].as_u64().and_then(|n| u16::try_from(n).ok()).ok_or("no version of the cluster")?;
    let rows = &window.rows[..window.rows.len().min(o.blocks)];
    let programs = bank::Programs::read(&table)?;
    let hashes = before.blockhashes.clone();
    let mut chain = state::Chain::new(&table, before)?;
    mark("state read");

    let blocks = each(rows.len(), o.jobs, || (window.unpacker(), HashMap::new()), |(unpacker, keys), n| {
        let block = corpus::read(window.raw(&rows[n], unpacker.as_mut().map_err(|e| e.clone())?)?)?;
        check_signatures(&block, keys)?;
        Ok(block)
    })?;
    mark("signatures checked");

    let feet = blocks.iter().map(|b| state::Footer::read(&b.raw[b.footer.clone()])).collect::<R<Vec<_>>>()?;
    let mut certificates = vec![];
    for foot in &feet {
        certificates.extend(foot.signed(chain.ranks.len(), shreds)?);
    }
    let keys = each(chain.ranks.len(), o.jobs, || (), |_, n| Ok(PublicKey::key_validate(&chain.ranks[n].bls).ok()))?;
    each(certificates.len(), o.jobs, || (), |_, n| {
        let (who, message, signature) = &certificates[n];
        check_certificate(&keys, who, message, signature)
    })?;
    mark("certificates checked");

    let parts = each(o.jobs, o.jobs, || (), |_, job| bank::work(&table, &programs, &blocks, &hashes, job, o.jobs))?;
    // No account that one worker wrote may have been named by another one; then the result is that of one long run in order.
    for n in 0..table.keys.len() {
        if parts.iter().any(|p| p.wrote[n]) && parts.iter().filter(|p| p.named[n]).count() > 1 {
            return no("two workers with the same account");
        }
    }
    mark("swaps done");

    let (mut found, mut tick, mut right) = (vec![], hashes[0], true);
    for (n, (row, block)) in rows.iter().zip(&blocks).enumerate() {
        tick = corpus::check_chain(block, tick)?;
        if state::header(&block.raw[block.header.clone()])? != chain.slot || row.parent != chain.slot {
            return no("a block with another parent");
        }
        let mut changes = bank::Lattice::zero();
        let (mut swaps, mut signatures, mut units) = (0, 0, 0);
        for done in parts.iter().map(|p| &p.blocks[n]) {
            changes.add(&done.changes);
            (swaps, signatures, units) = (swaps + done.swaps, signatures + done.signatures, units + done.units);
        }
        if swaps != block.transactions.len() as u64 {
            return no("a swap that no worker ran");
        }
        let own = chain.finish(row.slot, &tick, &feet[n], &row.vote, signatures, &changes)?;
        let same = own == feet[n].bank_hash;
        right &= same && units == row.units && tick == row.blockhash;
        found.push(json!({"slot": row.slot, "bank_hash": text(&own), "footer_bank_hash": text(&feet[n].bank_hash), "units": units,
                          "recorded_units": row.units, "swaps": swaps, "signatures": signatures, "blockhash_matches": tick == row.blockhash}));
        if !same {
            break;
        }
    }
    for key in &chain.written {
        if table.places.get(key).is_some_and(|&n| parts.iter().any(|p| p.named[n as usize])) {
            return no("an account that both a swap and the end of a block use");
        }
    }
    let whole = right && found.len() == window.rows.len();
    let books = if whole { Some(bank::books(&String::from_utf8_lossy(&corpus::file(&window.folder.join("books.txt"))?), &table, &parts)?) } else { None };
    mark("hashes compared");
    Ok(json!({"blocks": found, "certificates": certificates.len(), "accounts_in_books": books, "all_agree": right}))
}

fn main() {
    let mut o = Options { corpus: PathBuf::new(), jobs: 4, blocks: usize::MAX, out: None };
    let mut words = std::env::args().skip(1);
    while let Some(word) = words.next() {
        let mut value = || words.next().unwrap_or_else(|| panic!("{word} needs a value"));
        match &word[..] {
            "--jobs" => o.jobs = value().parse::<usize>().expect("a number").clamp(1, 256),
            "--blocks" => o.blocks = value().parse().expect("a number"),
            "--out" => o.out = Some(value().into()),
            _ => o.corpus = word.into(),
        }
    }
    let begin = Instant::now();
    let mut times = vec![];
    let found = replay(&o, &mut times);
    let seconds = begin.elapsed().as_secs_f64();
    let result = found.unwrap_or_else(|why| json!({"refused": why, "all_agree": false}));
    let good = result["all_agree"] == true;
    if let Some(out) = &o.out {
        let all = json!({"result": result, "jobs": o.jobs, "seconds": seconds, "seconds_until": times.iter().map(|(what, at)| json!([what, at])).collect::<Vec<_>>()});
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
