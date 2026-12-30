//! Reads one program file in hex on each line, and prints what solana-sbpf's own loader makes of it. Nothing is run.
//! A line is "no", or the first instruction, the length of the code and the length of the read-only data.
use solana_sbpf::{
    elf::{ElfError, Executable},
    memory_region::MemoryMapping,
    program::{BuiltinProgram, SBPFVersion},
    vm::{Config, ContextObject},
};
use std::{io::{stdin, BufRead}, sync::Arc};

struct Nobody;

impl ContextObject for Nobody {
    fn consume(&mut self, _: u64) {}
    fn get_remaining(&self) -> u64 {
        0
    }
    fn active_mapping_ptr(&mut self) -> std::ptr::NonNull<MemoryMapping> {
        unreachable!("nothing is run")
    }
}

fn read(bytes: &[u8], loader: &Arc<BuiltinProgram<Nobody>>) -> Result<String, ElfError> {
    let file = Executable::<Nobody>::load(bytes, loader.clone())?;
    Ok(format!("{} {} {}", file.get_entrypoint_instruction_offset(), file.get_text_bytes().1.len(), file.get_ro_section().len()))
}

fn main() {
    let config = Config { enabled_sbpf_versions: SBPFVersion::V3..=SBPFVersion::V3, ..Config::default() };
    let loader = Arc::new(BuiltinProgram::new_loader(config));
    for line in stdin().lock().lines() {
        let line = line.unwrap();
        let bytes: Vec<u8> = (0..line.len()).step_by(2).map(|n| u8::from_str_radix(&line[n..n + 2], 16).unwrap()).collect();
        println!("{}", read(&bytes, &loader).unwrap_or_else(|_| "no".into()));
    }
}
