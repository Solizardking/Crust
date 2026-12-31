//! Agave 4.5.2's own certificate check, on raw files. No RPC, no bank, no wallet; it reads and prints.
//!
//!   verify GENESIS_BIN GENESIS_HASH < footers.jsonl   one verdict per finalization certificate
//!   cases SEED COUNT                                  made-up certificates, for comparison with Lean
//!
//! `verify` trusts one input: the genesis hash. The network id, the BLS keys, the stake and the
//! ranks all come from the genesis file with that hash, by the rules of Agave's crates.
use agave_bls_cert_verify::cert_verify::{verify_certificate, Error};
use agave_votor_messages::{
    certificate::CertificateType, consensus_message::Block, stake::NonZeroStake,
    unverified_vote_message::UnverifiedCertificate,
};
use serde_json::{json, Value};
use solana_bls_signatures::{
    pubkey::{PopVerified, PubkeyAffine},
    Keypair, PubkeyCompressed, Signature, SignatureCompressed, SignatureProjective,
};
use solana_genesis_config::GenesisConfig;
use solana_hash::Hash;
use solana_signer_store::DecodeError;
use solana_stake_interface::state::StakeStateV2;
use solana_vote_interface::state::VoteStateVersions;
use std::{collections::HashMap, io::BufRead, str::FromStr};

type Row = (NonZeroStake, PopVerified<PubkeyAffine>);

fn verdict(e: &Error) -> &'static str {
    match e {
        Error::Decode(DecodeError::InputTooShort) => "short",
        Error::Decode(DecodeError::UnsupportedEncoding) => "encoding",
        Error::Decode(_) => "corrupt",
        Error::WrongEncoding => "base",
        Error::MissingRank => "rank",
        Error::VerifySig(solana_bls_signatures::BlsError::EmptyAggregation) => "empty",
        Error::VerifySig(_) => "signature",
        Error::NotEnoughStake { .. } => "stake",
        Error::BitmapOverlap => "overlap",
        Error::MissingRankMap => "table",
    }
}

/// Agave's verdict, with the weight it added up.
fn check(cert: UnverifiedCertificate, max: usize, table: &[Row]) -> String {
    let total: u64 = table.iter().map(|r| u64::from(r.0.get())).sum();
    let mut weight = 0u64;
    let said = verify_certificate(cert, max, NonZeroStake::new(total).unwrap(), |rank| {
        table.get(rank).map(|r| {
            weight += u64::from(r.0.get());
            *r
        })
    }, None);
    match said {
        Ok(_) => format!("ok {weight}"),
        Err(e) => verdict(&e).into(),
    }
}

fn need<T>(what: &str, v: Option<T>) -> T {
    v.unwrap_or_else(|| {
        eprintln!("refused: {what}");
        std::process::exit(1)
    })
}

struct Table {
    rows: Vec<Row>,
    shown: Vec<Value>,
}

/// `EpochStakes` for the epochs that genesis fixes, then `BLSPubkeyToRankMap::new`.
fn table(genesis: &GenesisConfig) -> Table {
    let mut stake: HashMap<_, u64> = HashMap::new();
    for a in genesis.accounts.values().filter(|a| a.owner == solana_stake_interface::program::ID) {
        if let Ok(StakeStateV2::Stake(_, s, _)) = bincode::deserialize(&a.data) {
            // Bootstrap stake counts in full from the start. Other stake would need the stake history.
            need("stake that is not bootstrap stake", (s.delegation.activation_epoch == u64::MAX).then_some(()));
            *stake.entry(s.delegation.voter_pubkey).or_default() += s.delegation.stake;
        }
    }
    let mut found = vec![];
    for (id, a) in genesis.accounts.iter().filter(|(_, a)| a.owner == solana_vote_interface::program::ID) {
        let amount = stake.get(id).copied().unwrap_or(0);
        let Ok(VoteStateVersions::V4(v)) = bincode::deserialize::<VoteStateVersions>(&a.data) else { continue };
        let (Some(amount), Some(raw)) = (NonZeroStake::new(amount), v.bls_pubkey_compressed) else { continue };
        let Ok(key) = PubkeyAffine::try_from(PubkeyCompressed(raw)) else { continue };
        // As in Agave: possession of a key in a vote account was proven when it was registered. For
        // accounts written into genesis nobody checked that; whoever trusts this genesis hash trusts it.
        found.push((amount, raw, v.node_pubkey, *id, unsafe { PopVerified::new_unchecked(key) }));
    }
    let once = |f: &(NonZeroStake, [u8; 48], _, _, _)| {
        found.iter().filter(|g| g.1 == f.1).count() == 1 && found.iter().filter(|g| g.2 == f.2).count() == 1
    };
    let mut rows: Vec<_> = found.iter().filter(|f| once(f)).collect();
    rows.sort_by(|a, b| b.0.get().cmp(&a.0.get()).then(a.1.cmp(&b.1)));
    need("genesis without voters", (!rows.is_empty() && rows.len() <= 2000).then_some(()));
    Table {
        shown: rows.iter().map(|r| json!({"vote": r.3.to_string(), "node": r.2.to_string(), "stake": u64::from(r.0.get()), "bls": hex::encode(r.1)})).collect(),
        rows: rows.iter().map(|r| (r.0, r.4)).collect(),
    }
}

fn verify(path: &str, anchor: &str) {
    let raw = std::fs::read(path).unwrap();
    let hash = solana_sha256(&raw);
    need("the genesis file does not have the expected hash", (hash == Hash::from_str(anchor).unwrap()).then_some(()));
    let genesis: GenesisConfig = need("genesis does not decode", bincode::deserialize(&raw).ok());
    need("genesis does not encode back to itself", (bincode::serialize(&genesis).unwrap() == raw).then_some(()));
    let shred_version = solana_shred_version::compute_shred_version(&hash, None);
    let (table, schedule) = (table(&genesis), &genesis.epoch_schedule);
    println!("{}", json!({"genesis": hash.to_string(), "shred_version": shred_version, "slots_per_epoch": schedule.slots_per_epoch,
        "last_epoch_fixed_by_genesis": schedule.get_leader_schedule_epoch(0), "table": table.shown}));
    for line in std::io::stdin().lock().lines() {
        let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let slot = v["slot"].as_u64().unwrap();
        let epoch = schedule.get_epoch(slot);
        let said = if epoch > schedule.get_leader_schedule_epoch(0) { vec![json!("unsupported epoch")] } else {
            let block = Block { slot, block_id: Hash::new_from_array(bytes(&v["block_id"]).try_into().unwrap()).into() };
            let one = |kind, part: &Value| {
                let compressed = SignatureCompressed(bytes(&part["signature"]).try_into().unwrap());
                let Ok(signature) = Signature::try_from(compressed) else { return json!("point") };
                json!(check(UnverifiedCertificate { cert_type: kind, signature, bitmap: bytes(&part["bitmap"]), shred_version }, table.rows.len(), &table.rows))
            };
            if v["notar"].is_null() { vec![one(CertificateType::FinalizeFast(block), &v["final"])] } else {
                vec![one(CertificateType::Notarize(block), &v["notar"]), one(CertificateType::Finalize(slot), &v["final"])]
            }
        };
        println!("{}", json!({"slot": slot, "epoch": epoch, "verdicts": said}));
    }
}

fn solana_sha256(raw: &[u8]) -> Hash {
    // GenesisConfig::hash hashes the serialization, which is the file.
    solana_sha256_hasher::hash(raw)
}
fn bytes(v: &Value) -> Vec<u8> {
    hex::decode(v.as_str().unwrap()).unwrap()
}

/// Small, fixed generator. The keys below are derived from it, belong to nobody and only sign made-up votes.
struct Dice(u64);
impl Dice {
    fn next(&mut self, n: u64) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        (z ^ (z >> 31)) % n
    }
}

fn encode(base: u8, marks: &[u8]) -> Vec<u8> {
    let per = if base == 0 { 8 } else { 5 };
    let mut out = vec![base];
    out.extend((marks.len() as u16).to_le_bytes());
    for c in marks.chunks(per) {
        out.push(c.iter().rev().fold(0u8, |a, m| a * (base + 2) + m));
    }
    out
}

fn cases(seed: u64, count: u64) {
    let keys: Vec<Keypair> = (0..24u8).map(|i| Keypair::derive(&[i + 1; 32]).unwrap()).collect();
    let mut d = Dice(seed);
    for _ in 0..count {
        let n = 1 + d.next(12) as usize;
        // Few different stakes, so that sums often land exactly on a threshold.
        let stakes: Vec<u64> = match d.next(4) {
            0 => vec![1; n],
            1 => (0..n).map(|_| 1 + d.next(5)).collect(),
            2 => (0..n).map(|_| 5 * (1 + d.next(4))).collect(),
            _ => (0..n).map(|_| 1 + d.next(1 << 40)).collect(),
        };
        let table: Vec<Row> = (0..n).map(|i| (NonZeroStake::new(stakes[i]).unwrap(), unsafe {
            PopVerified::new_unchecked(*keys[i].public)
        })).collect();
        let slot = match d.next(5) { 0 => d.next(u64::MAX), 1 => u64::MAX, _ => d.next(1 << 30) };
        let id: [u8; 32] = std::array::from_fn(|_| d.next(256) as u8);
        let shred = d.next(1 << 16) as u16;
        let block = Block { slot, block_id: Hash::new_from_array(id).into() };
        let kind = [CertificateType::Finalize(slot), CertificateType::FinalizeFast(block), CertificateType::Notarize(block),
            CertificateType::NotarizeFallback(block), CertificateType::Skip(slot), CertificateType::Genesis(block)][d.next(6) as usize];
        let mut max = n;
        let mut size = n;
        match d.next(12) { 0 => { max += 3; size += 1 + d.next(3) as usize } 1 => size += 1, 2 => size = 1 + d.next(n as u64) as usize, _ => {} }
        let base = if matches!(kind, CertificateType::NotarizeFallback(_) | CertificateType::Skip(_)) { d.next(2) } else { u64::from(d.next(12) == 0) } as u8;
        let odds = 2 + d.next(8);
        let marks: Vec<u8> = (0..size).map(|_| if d.next(odds) == 0 { 0 } else { 1 + (base * d.next(2) as u8) }).collect();
        let mut bitmap = encode(base, &marks);
        let mut cert = UnverifiedCertificate { cert_type: kind, signature: Signature([0; 192]), bitmap: vec![], shred_version: shred };
        let (first, second) = cert.get_vote_payload();
        // Everyone marked signs the message for the mark; ranks outside the table use spare keys.
        let mut signed = true;
        let mut wrong = first.clone();
        match d.next(10) { 0 => { let at = d.next(wrong.len() as u64) as usize; wrong[at] ^= 1 << d.next(8); signed = false } _ => {} }
        let sigs: Vec<SignatureProjective> = marks.iter().enumerate().filter(|m| *m.1 > 0)
            .map(|(i, m)| keys[i].sign(if *m == 1 { &wrong } else { second.as_ref().unwrap_or(&first) })).collect();
        if !signed && !marks.contains(&1) { signed = true }
        if let Ok(s) = SignatureProjective::aggregate(sigs.iter()) { cert.signature = s.into() }
        // Damage to the bitmap after signing. The signature then covers other ranks, unless the damage changes no mark.
        match d.next(14) {
            0 => { bitmap.truncate(d.next(bitmap.len() as u64) as usize) }
            1 => bitmap.push(d.next(256) as u8),
            2 => bitmap[0] = 2 + d.next(254) as u8,
            3 => { let at = 3 + d.next(bitmap.len() as u64 - 3) as usize; bitmap[at] = d.next(256) as u8;
                   let read = |b: &[u8], i: usize| if base == 0 { b[3 + i / 8] >> (i % 8) & 1 } else { b[3 + i / 5] / 3u8.pow(i as u32 % 5) % 3 };
                   if (0..size).any(|i| read(&bitmap, i) != marks[i]) { signed = false } }
            _ => {}
        }
        cert.bitmap = bitmap.clone();
        let name = format!("{kind:?}");
        let list: Vec<String> = stakes.iter().map(u64::to_string).collect();
        let payloads: Vec<String> = [Some(first), second].into_iter().flatten().map(hex::encode).collect();
        println!("{}|{max}|{}|{slot}|{}|{shred}|{}|{}\t{}|{}", list.join(","), name.split('(').next().unwrap(), hex::encode(id),
            hex::encode(bitmap), u8::from(signed), check(cert, max, &table), payloads.join(","));
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.iter().map(String::as_str).collect::<Vec<_>>()[..] {
        ["verify", path, hash] => verify(path, hash),
        ["cases", seed, count] => cases(seed.parse().unwrap(), count.parse().unwrap()),
        _ => { eprintln!("verify GENESIS_BIN GENESIS_HASH | cases SEED COUNT"); std::process::exit(2) }
    }
}
