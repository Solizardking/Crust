//! Reads one SBPF v3 program in hex on each line, and says whether solana-sbpf's own verifier accepts it. Nothing is run.
use solana_sbpf::{
    program::{FunctionRegistry, SBPFVersion},
    verifier::{RequisiteVerifier, Verifier},
    vm::Config,
};
use std::io::{BufRead, stdin};

fn main() {
    let (config, calls) = (Config::default(), FunctionRegistry::<usize>::default());
    for line in stdin().lock().lines() {
        let line = line.unwrap();
        let code: Vec<u8> = (0..line.len()).step_by(2).map(|n| u8::from_str_radix(&line[n..n + 2], 16).unwrap()).collect();
        println!("{}", u8::from(RequisiteVerifier::verify(&code, SBPFVersion::V3, &config, &calls).is_ok()));
    }
}
