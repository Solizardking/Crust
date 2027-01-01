//! Takes Agave's `merkle_tree.rs` from MERKLE_TREE_RS.
fn main() {
    println!("cargo::rerun-if-env-changed=MERKLE_TREE_RS");
    let from = std::env::var("MERKLE_TREE_RS").expect("set MERKLE_TREE_RS to Agave's ledger/src/shred/merkle_tree.rs");
    println!("cargo::rerun-if-changed={from}");
    let to = format!("{}/merkle_tree.rs", std::env::var("OUT_DIR").unwrap());
    std::fs::copy(&from, &to).expect("MERKLE_TREE_RS");
    println!("cargo::rustc-env=MERKLE_TREE_COPY={to}");
}
