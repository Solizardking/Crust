//! Agave 4.5.2's own block tree code on made-up blocks. No ledger, no key, no network; it reads and prints.
//!
//! The file `ledger/src/shred/merkle_tree.rs` is compiled unchanged. Only its leaves are put together here,
//! after `ledger/src/blockstore.rs:2091`.
//!
//!   source                  SHA-256 of the file that was compiled in
//!   block  < lines          `piece roots,...|parent slot|parent id`: prints `block id|path of the parent leaf`
//!   verify < lines          `block id|parent slot|parent id|pieces|path`: prints `ok` or `no`
#![allow(dead_code)]
use solana_hash::Hash;
use solana_sha256_hasher::{hash, hashv};
use std::io::BufRead;

mod shred {
    #[derive(Debug)]
    pub enum Error {
        EmptyIterator,
        InvalidMerkleProof,
    }
    pub mod merkle_tree {
        include!(env!("MERKLE_TREE_COPY"));
    }
}
use shred::merkle_tree::{MerkleTree, SIZE_OF_MERKLE_PROOF_ENTRY, get_proof_size, hash_as_merkle_proof_entry, verify_merkle_proof};

fn id(text: &str) -> Hash {
    Hash::new_from_array(hex::decode(text).unwrap().try_into().unwrap())
}

fn parent_leaf(slot: &str, parent: &str, pieces: u32) -> Hash {
    hashv(&[&slot.parse::<u64>().unwrap().to_le_bytes(), id(parent).as_ref(), &pieces.to_le_bytes()])
}

fn block(f: &[&str]) -> String {
    let pieces: Vec<Hash> = f[0].split(',').map(id).collect();
    let n = pieces.len();
    let leaves = pieces.into_iter().chain([parent_leaf(f[1], f[2], n as u32)]).map(Ok);
    let tree = MerkleTree::try_new_with_len(leaves, n + 1).unwrap();
    let path: Vec<String> = tree.make_merkle_proof(n, n + 1).map(|e| hex::encode(e.unwrap())).collect();
    format!("{}|{}", hex::encode(tree.root()), path.concat())
}

fn verify(f: &[&str]) -> String {
    let pieces: u32 = f[3].parse().unwrap();
    let path = hex::decode(f[4]).unwrap();
    // The size rule of `DoubleMerkleMeta`: every path has `get_proof_size(pieces + 1)` entries.
    let size = usize::from(get_proof_size(pieces as usize + 1)) * SIZE_OF_MERKLE_PROOF_ENTRY;
    let leaf = parent_leaf(f[1], f[2], pieces);
    let ok = pieces > 0 && path.len() == size && verify_merkle_proof(hash_as_merkle_proof_entry(&leaf), pieces as usize, &path, id(f[0])).is_ok();
    if ok { "ok" } else { "no" }.into()
}

fn main() {
    let verb = std::env::args().nth(1).unwrap_or_default();
    let run: fn(&[&str]) -> String = match verb.as_str() {
        "source" => return println!("{}", hex::encode(hash(include_bytes!(env!("MERKLE_TREE_COPY"))))),
        "block" => block,
        "verify" => verify,
        _ => panic!("source | block | verify"),
    };
    for line in std::io::stdin().lock().lines() {
        println!("{}", run(&line.unwrap().split('|').collect::<Vec<_>>()));
    }
}
