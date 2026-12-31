//! Loads the two programs of the window and runs them: sBPF v3 and v0, the 64-bit instructions that they have, every unit counted.
//!
//! The rules are those of `research/cv16/sbpf.py` and `research/cv17/sbpf_v0.py`. An instruction or a syscall that is not here is
//! refused when it is reached, and so is every fault: a block of this window has no transaction that fails.
use crate::corpus::{no, Bytes, R};

pub const CODE: u64 = 1 << 32;
pub const STACK: u64 = 2 << 32;
pub const HEAP: u64 = 3 << 32;
pub const INPUT: u64 = 4 << 32;
pub const SPARE: u64 = 10_240;
const FRAME: u64 = 4096;
const DEPTH: usize = 64;
const HEAP_SIZE: usize = 32 * 1024;
const TRAP: u8 = 0;
const SYSCALL: u8 = 1;
const LOCAL: u8 = 2;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Syscall {
    Copy,
    Move,
    Fill,
    Compare,
    LogNumbers,
    LogUnits,
    Log,
    Invoke,
}
const SYSCALLS: [(&str, Syscall); 8] = [
    ("sol_memcpy_", Syscall::Copy), ("sol_memmove_", Syscall::Move), ("sol_memset_", Syscall::Fill), ("sol_memcmp_", Syscall::Compare),
    ("sol_log_64_", Syscall::LogNumbers), ("sol_log_compute_units_", Syscall::LogUnits), ("sol_log_", Syscall::Log), ("sol_invoke_signed_c", Syscall::Invoke),
];

/// The 32-bit MurmurHash3 of a name, with seed 0.
fn identifier(name: &str) -> u32 {
    let mix = |w: u32| w.wrapping_mul(0xCC9E_2D51).rotate_left(15).wrapping_mul(0x1B87_3593);
    let mut total = 0u32;
    let words = name.as_bytes().chunks_exact(4);
    let rest = words.remainder().iter().rev().fold(0u32, |v, &b| v << 8 | b as u32);
    for w in words {
        total = (total ^ mix(u32::from_le_bytes(w.try_into().unwrap()))).rotate_left(13).wrapping_mul(5).wrapping_add(0xE654_6B64);
    }
    total ^= mix(rest) ^ name.len() as u32;
    total = (total ^ total >> 16).wrapping_mul(0x85EB_CA6B);
    total = (total ^ total >> 13).wrapping_mul(0xC2B2_AE35);
    total ^ total >> 16
}

/// One instruction, ready to run. `value` is the constant with its sign, the place that a jump or a call goes to, or a syscall.
#[derive(Clone, Copy)]
struct Step {
    op: u8,
    dst: u8,
    src: u8,
    offset: i16,
    target: u32,
    value: u64,
}

pub struct Program {
    steps: Vec<Step>,
    entry: usize,
    /// Read-only memory and where it starts: the constants of a v3 file, or the whole v0 file.
    constants: Vec<u8>,
    constants_at: u64,
    /// Where the code of a v0 file starts in memory, for calls through a register.
    code_at: Option<u64>,
}

fn put(raw: &mut [u8], at: usize, value: &[u8]) -> R<()> {
    raw.get_mut(at..at + value.len()).ok_or("a relocation outside the file")?.copy_from_slice(value);
    Ok(())
}
fn at(raw: &[u8], place: u64) -> Bytes<'_> {
    Bytes { raw, at: place as usize }
}

impl Program {
    pub fn load(elf: &[u8]) -> R<Program> {
        let mut r = Bytes::new(elf);
        if r.take(16)? != b"\x7fELF\x02\x01\x01\0\0\0\0\0\0\0\0\0" {
            return no("not a program file");
        }
        let (_, machine, version, entry, headers, sections, flags) = (r.u16()?, r.u16()?, r.u32()?, r.u64()?, r.u64()?, r.u64()?, r.u32()?);
        if ![247, 263].contains(&machine) || version != 1 {
            return no("a file for another machine");
        }
        match flags {
            3 if machine == 247 => Self::v3(elf, entry, headers, r),
            0 => Self::v0(elf, entry, sections, r),
            _ => no("a program of another version"),
        }
    }

    fn v3(elf: &[u8], entry: u64, headers: u64, mut r: Bytes) -> R<Program> {
        let (size, header_size, count) = (r.u16()?, r.u16()?, r.u16()? as usize);
        if (headers, size, header_size) != (64, 64, 56) || count == 0 || elf.len() < 64 + 56 * count {
            return no("a program file of another layout");
        }
        let has_constants = at(elf, 68).u32()? == 4;
        let wanted: &[(u32, u32, u64)] = if has_constants { &[(1, 4, 0), (1, 1, CODE)] } else { &[(1, 1, CODE)] };
        if count < wanted.len() {
            return no("a program file of another layout");
        }
        let (mut parts, mut next) = (vec![], 64 + 56 * count as u64);
        for (n, want) in wanted.iter().enumerate() {
            let mut p = at(elf, 64 + 56 * n as u64);
            let (kind, access, offset, start, physical, size, memory) = (p.u32()?, p.u32()?, p.u64()?, p.u64()?, p.u64()?, p.u64()?, p.u64()?);
            if (kind, access, start) != *want || physical != start || offset != next || offset >= elf.len() as u64 || size != memory || size % 8 != 0 {
                return no("a program file of another layout");
            }
            parts.push(at(elf, offset).many(size, 1)?);
            next += size;
        }
        let code = parts[parts.len() - 1];
        if entry % 8 != 0 || entry < CODE || entry >= CODE + code.len() as u64 {
            return no("a program file of another layout");
        }
        Ok(Program {
            steps: decode(code, None)?, entry: (entry - CODE) as usize / 8, constants: if has_constants { parts[0].to_vec() } else { vec![] }, constants_at: 0, code_at: None,
        })
    }

    fn v0(elf: &[u8], entry: u64, sections: u64, mut r: Bytes) -> R<Program> {
        r.take(6)?;
        let (row, count, names) = (r.u16()? as u64, r.u16()? as u64, r.u16()? as u64);
        if sections == 0 || count == 0 || names >= count || row != 64 {
            return no("a file without a list of its sections");
        }
        // (address, place, size, link, size of a row) of a section
        let section = |n: u64| -> R<(u32, u64, u64, u64, u64, u64)> {
            let mut s = at(elf, sections + n * row);
            let (name, _, _, address, place, size, link, _, _, each) = (s.u32()?, s.u32()?, s.u64()?, s.u64()?, s.u64()?, s.u64()?, s.u32()?, s.u32()?, s.u64()?, s.u64()?);
            Ok((name, address, place, size, link as u64, each))
        };
        let string = |table: u64, n: u32| -> R<String> {
            let (_, _, place, size, _, _) = section(table)?;
            let held = at(elf, place).many(size, 1)?.get(n as usize..).ok_or("a name outside its list")?;
            Ok(String::from_utf8_lossy(&held[..held.iter().position(|&b| b == 0).ok_or("a name without an end")?]).into_owned())
        };
        let mut found = std::collections::HashMap::new();
        for n in 0..count {
            let s = section(n)?;
            found.insert(string(names, s.0)?, s);
        }
        let &(_, text, place, size, _, _) = found.get(".text").ok_or("a file without code")?;
        if size % 8 != 0 || text != place || entry < text || entry >= text + size || (entry - text) % 8 != 0 {
            return no("a file whose code is at another place");
        }
        let inside = |n: u64| n >= place && n < place + size && (n - place) % 8 == 0;
        let (mut image, mut calls) = (elf.to_vec(), std::collections::HashMap::new());
        if let Some(&(_, _, rows, total, _, each)) = found.get(".rel.dyn") {
            if each != 16 {
                return no("relocations of another size");
            }
            for n in 0..total / each {
                let mut p = at(elf, rows + n * each);
                let (offset, kind, symbol) = (p.u64()?, p.u32()?, p.u32()? as u64);
                match kind {
                    8 if inside(offset) => {
                        if at(&image, offset).u8()? != 0x18 {
                            return no("a relocation of another instruction");
                        }
                        let low = at(&image, offset + 4).u32()? as u64 | (at(&image, offset + 12).u32()? as u64) << 32;
                        let value = low.wrapping_add(CODE);
                        put(&mut image, offset as usize + 4, &(value as u32).to_le_bytes())?;
                        put(&mut image, offset as usize + 12, &((value >> 32) as u32).to_le_bytes())?;
                    }
                    8 => {
                        let value = at(&image, offset.wrapping_add(4)).u32()? as u64 + CODE;
                        put(&mut image, offset as usize, &value.to_le_bytes())?;
                    }
                    10 if inside(offset) => {
                        let &(_, _, symbols, bytes, link, width) = found.get(".dynsym").ok_or("a relocation without its symbol")?;
                        if width != 24 || symbol >= bytes / width {
                            return no("a relocation without its symbol");
                        }
                        let mut p = at(elf, symbols + symbol * width);
                        let (name, _, _, home, value) = (p.u32()?, p.u8()?, p.u8()?, p.u16()?, p.u64()?);
                        let to = if home == 0 { Err(identifier(&string(link, name)?)) } else { Ok((value.wrapping_sub(text) / 8) as usize) };
                        calls.insert((offset - place) as usize / 8, to);
                    }
                    _ => return no("a relocation of another kind"),
                }
            }
        }
        let code = image[place as usize..(place + size) as usize].to_vec();
        Ok(Program { steps: decode(&code, Some(&calls))?, entry: (entry - text) as usize / 8, constants: image, constants_at: CODE, code_at: Some(CODE + place) })
    }
}

type Calls = std::collections::HashMap<usize, Result<usize, u32>>;

/// `calls` says where the calls of a v0 file go; a v3 file has none.
fn decode(code: &[u8], calls: Option<&Calls>) -> R<Vec<Step>> {
    let count = code.len() / 8;
    let trap = Step { op: TRAP, dst: 0, src: 0, offset: 0, target: 0, value: 0 };
    let (mut steps, mut starts) = (vec![trap; count], vec![false; count]);
    let mut n = 0;
    while n < count {
        starts[n] = true;
        n += if code[8 * n] == 0x18 { 2 } else { 1 };
    }
    let place = |to: i64| -> Option<u32> { usize::try_from(to).ok().filter(|&t| t < count && starts[t]).map(|t| t as u32) };
    for n in (0..count).filter(|&n| starts[n]) {
        let raw = &code[8 * n..8 * n + 8];
        let (op, dst, src) = (raw[0], raw[1] & 15, raw[1] >> 4);
        let (offset, imm) = (i16::from_le_bytes([raw[2], raw[3]]), i32::from_le_bytes(raw[4..].try_into().unwrap()));
        let store = matches!(op, 0x72 | 0x6A | 0x62 | 0x7A | 0x73 | 0x6B | 0x63 | 0x7B);
        if src > 10 || dst > if store { 10 } else { 9 } {
            continue;
        }
        let mut step = Step { op, dst, src, offset, target: 0, value: imm as i64 as u64 };
        let known = match op {
            0x18 => {
                if n + 1 >= count || src != 0 || offset != 0 || code[8 * n + 8..8 * n + 12] != [0; 4] {
                    continue;
                }
                step.value = imm as u32 as u64 | (u32::from_le_bytes(code[8 * n + 12..8 * n + 16].try_into().unwrap()) as u64) << 32;
                true
            }
            0x37 | 0x97 => imm != 0,
            0x67 | 0x77 | 0xC7 => (0..64).contains(&imm),
            0x71 | 0x69 | 0x61 | 0x79 | 0x95 => true,
            0x07 | 0x17 | 0x27 | 0x47 | 0x57 | 0xA7 | 0xB7 | 0x87 => true,
            0x0F | 0x1F | 0x2F | 0x3F | 0x4F | 0x5F | 0x6F | 0x7F | 0x9F | 0xAF | 0xBF | 0xCF => true,
            _ if store => true,
            0x05 | 0x15 | 0x25 | 0x35 | 0x45 | 0x55 | 0x65 | 0x75 | 0xA5 | 0xB5 | 0xC5 | 0xD5 | 0x1D | 0x2D | 0x3D | 0x4D | 0x5D | 0x6D | 0x7D | 0xAD | 0xBD | 0xCD | 0xDD => {
                match place(n as i64 + 1 + offset as i64) {
                    Some(to) => step.target = to,
                    None => continue,
                }
                true
            }
            0x85 => {
                let to = match calls.and_then(|c| c.get(&n)) {
                    Some(&to) => to.map(|t| t as i64),
                    None if src == 1 => Ok(n as i64 + 1 + imm as i64),
                    None if src == 0 || calls.is_some() => Err(imm as u32),
                    None => continue,
                };
                match to {
                    Ok(to) => match place(to) {
                        Some(to) => (step.op, step.target) = (LOCAL, to),
                        None => continue,
                    },
                    Err(hash) => match SYSCALLS.iter().position(|(name, _)| identifier(name) == hash) {
                        Some(which) => (step.op, step.target) = (SYSCALL, which as u32),
                        None => continue,
                    },
                }
                true
            }
            0x8D => calls.is_some() && (0..10).contains(&imm),
            _ => false,
        };
        if known {
            steps[n] = step;
        }
    }
    Ok(steps)
}

/// Part of the input of a program: the data of an account, or what stands between two of them.
pub struct Region {
    pub start: u64,
    pub place: usize,
    pub size: usize,
    pub writable: bool,
    pub written: bool,
}

/// An account in the input. `head` is the place of its owner, lamports and length; `region` that of its data.
pub struct Held {
    pub position: u8,
    pub head: usize,
    pub region: usize,
}

/// The memory of one running program, and who runs it. It is used again for the next program, with everything set back to zero.
pub struct Frame {
    pub input: Vec<u8>,
    pub regions: Vec<Region>,
    pub accounts: Vec<Held>,
    pub program: u8,
    pub signers: u64,
    pub writable: u64,
    pub data_at: u64,
    stack: Vec<u8>,
    heap: Vec<u8>,
    stack_used: usize,
    heap_used: usize,
    scratch: Vec<u8>,
}

impl Default for Frame {
    fn default() -> Self {
        Frame {
            input: vec![], regions: vec![], accounts: vec![], program: 0, signers: 0, writable: 0, data_at: 0, stack: vec![0; FRAME as usize * DEPTH],
            heap: vec![0; HEAP_SIZE], stack_used: 0, heap_used: 0, scratch: vec![],
        }
    }
}

fn wrong<T>(at: u64) -> R<T> {
    Err(format!("memory at {at:#x}"))
}

impl Frame {
    pub fn clear(&mut self) {
        self.stack[..self.stack_used].fill(0);
        self.heap[..self.heap_used].fill(0);
        (self.stack_used, self.heap_used) = (0, 0);
        self.input.clear();
        self.regions.clear();
        self.accounts.clear();
    }

    #[inline(always)]
    fn region(&self, at: u64, size: usize) -> R<(usize, usize)> {
        for (n, r) in self.regions.iter().enumerate() {
            let inside = at.wrapping_sub(r.start);
            if inside < r.size as u64 {
                return if size as u64 <= r.size as u64 - inside { Ok((n, r.place + inside as usize)) } else { wrong(at) };
            }
        }
        wrong(at)
    }

    /// These bytes, which have to lie in one part of the memory. An empty range is always fine.
    #[inline(always)]
    fn read<'a>(&'a self, program: &'a Program, at: u64, size: usize) -> R<&'a [u8]> {
        let (memory, start) = match at >> 32 {
            _ if size == 0 => return Ok(&[]),
            2 => (&self.stack, (at - STACK) as usize),
            4 => (&self.input, self.region(at, size)?.1),
            3 => (&self.heap, (at - HEAP) as usize),
            n if n == program.constants_at >> 32 => (&program.constants, (at - program.constants_at) as usize),
            _ => return wrong(at),
        };
        match start.checked_add(size).and_then(|end| memory.get(start..end)) {
            Some(found) => Ok(found),
            None => wrong(at),
        }
    }

    #[inline(always)]
    fn write(&mut self, at: u64, size: usize) -> R<&mut [u8]> {
        let (memory, start) = match at >> 32 {
            _ if size == 0 => return Ok(&mut []),
            2 => {
                let start = (at - STACK) as usize;
                if size > self.stack.len() - start.min(self.stack.len()) {
                    return wrong(at);
                }
                self.stack_used = self.stack_used.max(start + size);
                (&mut self.stack, start)
            }
            4 => {
                let (n, place) = self.region(at, size)?;
                if !self.regions[n].writable {
                    return Err(format!("a write to read-only memory at {at:#x}"));
                }
                self.regions[n].written = true;
                (&mut self.input, place)
            }
            3 => {
                let start = (at - HEAP) as usize;
                if size > HEAP_SIZE - start.min(HEAP_SIZE) {
                    return wrong(at);
                }
                self.heap_used = self.heap_used.max(start + size);
                (&mut self.heap, start)
            }
            _ => return wrong(at),
        };
        match memory.get_mut(start..start + size) {
            Some(found) => Ok(found),
            None => wrong(at),
        }
    }
}

/// What a syscall can use: the memory, and the units that are left.
pub struct Machine<'a> {
    pub frame: &'a mut Frame,
    pub program: &'a Program,
    pub left: u64,
}

impl Machine<'_> {
    pub fn pay(&mut self, units: u64) -> R<()> {
        self.left = self.left.checked_sub(units).ok_or("a syscall that costs more units than are left")?;
        Ok(())
    }
    pub fn read(&self, at: u64, size: u64, aligned: u64) -> R<&[u8]> {
        if size > i64::MAX as u64 || size > 0 && at % aligned != 0 {
            return no("a range that is too long, or at a wrong address");
        }
        self.frame.read(self.program, at, size as usize)
    }
    pub fn write(&mut self, at: u64, value: &[u8]) -> R<()> {
        self.frame.write(at, value.len())?.copy_from_slice(value);
        Ok(())
    }
}

/// Who runs calls from one program to another.
pub trait Caller {
    fn invoke(&mut self, machine: &mut Machine, arguments: [u64; 5]) -> R<()>;
}

fn syscall(which: Syscall, m: &mut Machine, a: [u64; 5], caller: &mut impl Caller) -> R<u64> {
    match which {
        Syscall::Copy | Syscall::Move => {
            m.pay((a[2] / 250).max(10))?;
            if which == Syscall::Copy && a[0].abs_diff(a[1]) < a[2] {
                return no("sol_memcpy_ between ranges that overlap");
            }
            let mut held = std::mem::take(&mut m.frame.scratch);
            held.clear();
            held.extend_from_slice(m.read(a[1], a[2], 1)?);
            m.write(a[0], &held)?;
            m.frame.scratch = held;
        }
        Syscall::Fill => {
            m.pay((a[2] / 250).max(10))?;
            let size = usize::try_from(a[2]).ok().filter(|&n| n <= i64::MAX as usize).ok_or("a range that is too long")?;
            m.frame.write(a[0], size)?.fill(a[1] as u8);
        }
        Syscall::Compare => {
            m.pay((a[2] / 250).max(10))?;
            let (x, y) = (m.read(a[0], a[2], 1)?, m.read(a[1], a[2], 1)?);
            let found = x.iter().zip(y).find(|(x, y)| x != y).map_or(0, |(&x, &y)| x as i32 - y as i32);
            if a[3] % 4 != 0 {
                return no("a result at a wrong address");
            }
            m.write(a[3], &found.to_le_bytes())?;
        }
        Syscall::LogNumbers | Syscall::LogUnits => m.pay(100)?,
        Syscall::Log => {
            m.pay(a[1].max(100))?;
            std::str::from_utf8(m.read(a[0], a[1], 1)?).map_err(|_| "a message that is not UTF-8")?;
        }
        Syscall::Invoke => caller.invoke(m, a)?,
    }
    Ok(0)
}

/// Runs a program on the input in `frame`. Returns what it returned and the units that it used, at most `limit`.
pub fn run(program: &Program, frame: &mut Frame, limit: u64, caller: &mut impl Caller) -> R<(u64, u64)> {
    let mut reg = [0u64; 16];
    (reg[1], reg[2], reg[10]) = (INPUT, frame.data_at, STACK + FRAME);
    let (mut pc, mut units) = (program.entry, 0u64);
    let mut open: Vec<(usize, [u64; 5])> = Vec::with_capacity(8);
    let steps = &program.steps[..];
    macro_rules! load {
        ($i:ident, $size:literal, $kind:ty) => {
            reg[($i.dst & 15) as usize] =
                <$kind>::from_le_bytes(frame.read(program, reg[($i.src & 15) as usize].wrapping_add($i.offset as i64 as u64), $size)?.try_into().unwrap()) as u64
        };
    }
    macro_rules! store {
        ($i:ident, $size:literal, $value:expr) => {{
            let value: u64 = $value;
            frame.write(reg[($i.dst & 15) as usize].wrapping_add($i.offset as i64 as u64), $size)?.copy_from_slice(&value.to_le_bytes()[..$size])
        }};
    }
    loop {
        if units == limit {
            return no("a program that uses all its units");
        }
        let Some(&i) = steps.get(pc) else { return no("running past the code") };
        pc += 1;
        units += 1;
        let (d, s) = ((i.dst & 15) as usize, (i.src & 15) as usize);
        let (a, b, k) = (reg[d], reg[s], i.value);
        macro_rules! jump {
            ($yes:expr) => {
                if $yes {
                    pc = i.target as usize
                }
            };
        }
        match i.op {
            0x18 => {
                reg[d] = k;
                pc += 1;
            }
            0x71 => load!(i, 1, u8),
            0x69 => load!(i, 2, u16),
            0x61 => load!(i, 4, u32),
            0x79 => load!(i, 8, u64),
            0x72 => store!(i, 1, k),
            0x6A => store!(i, 2, k),
            0x62 => store!(i, 4, k),
            0x7A => store!(i, 8, k),
            0x73 => store!(i, 1, b),
            0x6B => store!(i, 2, b),
            0x63 => store!(i, 4, b),
            0x7B => store!(i, 8, b),
            0x07 => reg[d] = a.wrapping_add(k),
            0x0F => reg[d] = a.wrapping_add(b),
            0x17 => reg[d] = a.wrapping_sub(k),
            0x1F => reg[d] = a.wrapping_sub(b),
            0x27 => reg[d] = a.wrapping_mul(k),
            0x2F => reg[d] = a.wrapping_mul(b),
            0x37 => reg[d] = a / k,
            0x3F => reg[d] = a.checked_div(b).ok_or("a division by zero")?,
            0x97 => reg[d] = a % k,
            0x9F => reg[d] = a.checked_rem(b).ok_or("a division by zero")?,
            0x47 => reg[d] = a | k,
            0x4F => reg[d] = a | b,
            0x57 => reg[d] = a & k,
            0x5F => reg[d] = a & b,
            0xA7 => reg[d] = a ^ k,
            0xAF => reg[d] = a ^ b,
            0xB7 => reg[d] = k,
            0xBF => reg[d] = b,
            0x67 => reg[d] = a << (k & 63),
            0x6F => reg[d] = a << (b & 63),
            0x77 => reg[d] = a >> (k & 63),
            0x7F => reg[d] = a >> (b & 63),
            0xC7 => reg[d] = (a as i64 >> (k & 63)) as u64,
            0xCF => reg[d] = (a as i64 >> (b & 63)) as u64,
            0x87 => reg[d] = a.wrapping_neg(),
            0x05 => pc = i.target as usize,
            0x15 => jump!(a == k),
            0x1D => jump!(a == b),
            0x25 => jump!(a > k),
            0x2D => jump!(a > b),
            0x35 => jump!(a >= k),
            0x3D => jump!(a >= b),
            0x45 => jump!(a & k != 0),
            0x4D => jump!(a & b != 0),
            0x55 => jump!(a != k),
            0x5D => jump!(a != b),
            0x65 => jump!(a as i64 > k as i64),
            0x6D => jump!(a as i64 > b as i64),
            0x75 => jump!(a as i64 >= k as i64),
            0x7D => jump!(a as i64 >= b as i64),
            0xA5 => jump!(a < k),
            0xAD => jump!(a < b),
            0xB5 => jump!(a <= k),
            0xBD => jump!(a <= b),
            0xC5 => jump!((a as i64) < k as i64),
            0xCD => jump!((a as i64) < b as i64),
            0xD5 => jump!(a as i64 <= k as i64),
            0xDD => jump!(a as i64 <= b as i64),
            SYSCALL => {
                let mut m = Machine { frame, program, left: limit - units };
                reg[0] = syscall(SYSCALLS[i.target as usize].1, &mut m, [reg[1], reg[2], reg[3], reg[4], reg[5]], caller)?;
                units = limit - m.left;
            }
            LOCAL | 0x8D => {
                if open.len() == DEPTH - 1 {
                    return no("calls nested too deep");
                }
                let to = if i.op == LOCAL {
                    i.target as usize
                } else {
                    let start = program.code_at.ok_or("a call through a register")?;
                    let inside = reg[(k & 15) as usize].wrapping_sub(start);
                    if inside % 8 != 0 || inside / 8 >= steps.len() as u64 {
                        return no("a call to a place outside the code");
                    }
                    (inside / 8) as usize
                };
                open.push((pc, reg[6..11].try_into().unwrap()));
                reg[10] += FRAME;
                pc = to;
            }
            0x95 => match open.pop() {
                Some((back, kept)) => {
                    pc = back;
                    reg[6..11].copy_from_slice(&kept);
                }
                None => return Ok((reg[0], units)),
            },
            _ => return Err(format!("an instruction that this replay does not know, at {}", pc - 1)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Nobody;
    impl Caller for Nobody {
        fn invoke(&mut self, _: &mut Machine, _: [u64; 5]) -> R<()> {
            no("nobody to call")
        }
    }

    fn ins(op: u8, dst: u8, src: u8, offset: i16, imm: i32) -> [u8; 8] {
        let ([a, b], [c, d, e, f]) = (offset.to_le_bytes(), imm.to_le_bytes());
        [op, src << 4 | dst, a, b, c, d, e, f]
    }

    /// Runs this v3 code on 16 bytes that it may write and 8 that it may only read.
    fn try_code(code: &[[u8; 8]], limit: u64) -> R<(u64, u64)> {
        let program = Program { steps: decode(&code.concat(), None)?, entry: 0, constants: vec![7; 8], constants_at: 0, code_at: None };
        let mut frame = Frame { input: (1..=24).collect(), ..Frame::default() };
        frame.regions = vec![Region { start: INPUT, place: 0, size: 16, writable: true, written: false }, Region { start: INPUT + 16, place: 16, size: 8, writable: false, written: false }];
        run(&program, &mut frame, limit, &mut Nobody)
    }
    const EXIT: [u8; 8] = [0x95, 0, 0, 0, 0, 0, 0, 0];

    #[test]
    fn arithmetic_and_jumps_follow_plain_integers() {
        let numbers = [0i32, 1, -1, 2, 7, 63, -64, i32::MAX, i32::MIN];
        for (x, y) in numbers.iter().flat_map(|&x| numbers.map(|y| (x, y))) {
            let (a, b) = (x as i64 as u64, y as i64 as u64);
            let shift = b % 64;
            let cases = [
                (0x07, Some(a.wrapping_add(b))), (0x17, Some(a.wrapping_sub(b))), (0x27, Some(a.wrapping_mul(b))), (0x37, a.checked_div(b)),
                (0x97, a.checked_rem(b)), (0x47, Some(a | b)), (0x57, Some(a & b)), (0xA7, Some(a ^ b)), (0xB7, Some(b)),
                (0x67, Some(a << shift)), (0x77, Some(a >> shift)), (0xC7, Some((a as i64 >> shift) as u64)),
            ];
            for (op, want) in cases {
                let with_register = try_code(&[ins(0xB7, 0, 0, 0, x), ins(0xB7, 3, 0, 0, y), ins(op | 8, 0, 3, 0, 0), EXIT], 9);
                assert_eq!(with_register.ok(), want.map(|w| (w, 4)), "{op:#x} {x} {y}");
                // A constant that no program can have is refused, and not brought into range.
                let want = if matches!(op, 0x67 | 0x77 | 0xC7) && !(0..64).contains(&y) { None } else { want };
                let with_constant = try_code(&[ins(0xB7, 0, 0, 0, x), ins(op, 0, 0, 0, y), EXIT], 9);
                assert_eq!(with_constant.ok(), want.map(|w| (w, 3)), "{op:#x} {x} {y}");
            }
            let (s, t) = (a as i64, b as i64);
            let jumps = [
                (0x15, a == b), (0x55, a != b), (0x25, a > b), (0x35, a >= b), (0xA5, a < b), (0xB5, a <= b), (0x45, a & b != 0),
                (0x65, s > t), (0x75, s >= t), (0xC5, s < t), (0xD5, s <= t),
            ];
            for (op, want) in jumps {
                for by in [0, 8] {
                    let code = [ins(0xB7, 1, 0, 0, x), ins(0xB7, 3, 0, 0, y), ins(op | by, 1, if by == 8 { 3 } else { 0 }, 1, if by == 8 { 0 } else { y }), EXIT, ins(0xB7, 0, 0, 0, 1), EXIT];
                    assert_eq!(try_code(&code, 9), Ok((want as u64, if want { 5 } else { 4 })), "{op:#x} {x} {y}");
                }
            }
        }
    }

    #[test]
    fn memory_ends_where_it_ends() {
        let input = |at: i16, op: u8| try_code(&[ins(op, 0, 1, at, 0), EXIT], 9).map(|r| r.0);
        assert_eq!(input(8, 0x79), Ok(u64::from_le_bytes([9, 10, 11, 12, 13, 14, 15, 16])));
        assert_eq!(input(23, 0x71), Ok(24));
        for (at, op) in [(9, 0x79), (17, 0x79), (24, 0x71), (-1, 0x71)] {
            assert!(input(at, op).is_err(), "{at}");
        }
        let store = |base: u8, at: i16| try_code(&[ins(0x7A, base, 0, at, 5), ins(0x79, 0, base, at, 0), EXIT], 9).map(|r| r.0);
        assert_eq!((store(1, 0), store(10, -8)), (Ok(5), Ok(5)));
        for (base, at) in [(1, 9), (1, 16), (2, 0), (10, i16::MIN)] {
            assert!(store(base, at).is_err(), "{base} {at}");
        }
    }

    #[test]
    fn what_is_not_known_is_refused() {
        for op in 0..=255u8 {
            let known = [0x71, 0x69, 0x61, 0x79, 0x95, 0x07, 0x17, 0x27, 0x37, 0x47, 0x57, 0x67, 0x77, 0x87, 0x97, 0xA7, 0xB7, 0xC7, 0x0F, 0x1F, 0x2F, 0x3F, 0x4F, 0x5F, 0x6F,
                0x7F, 0x9F, 0xAF, 0xBF, 0xCF, 0x72, 0x6A, 0x62, 0x7A, 0x73, 0x6B, 0x63, 0x7B, 0x05, 0x15, 0x25, 0x35, 0x45, 0x55, 0x65, 0x75, 0xA5, 0xB5, 0xC5, 0xD5, 0x1D, 0x2D,
                0x3D, 0x4D, 0x5D, 0x6D, 0x7D, 0xAD, 0xBD, 0xCD, 0xDD];
            let found = try_code(&[ins(0xB7, 3, 0, 0, 1), ins(op, 1, if [0x71, 0x69, 0x61, 0x79].contains(&op) { 1 } else { 3 }, 0, 1), EXIT], 9);
            assert_eq!(found.is_ok(), known.contains(&op), "{op:#x} {found:?}");
        }
        assert!(try_code(&[ins(0x05, 0, 0, 5, 0), EXIT], 9).is_err());
        assert!(try_code(&[ins(0xB7, 10, 0, 0, 1), EXIT], 9).is_err());
        assert!(try_code(&[ins(0x05, 0, 0, -1, 0)], 1000).is_err());
        assert!(try_code(&[ins(0x85, 0, 1, 0, -1)], 1000).is_err());
        assert!(try_code(&[ins(0x85, 0, 0, 0, 12345), EXIT], 1000).is_err());
        assert_eq!((try_code(&[EXIT], 1), try_code(&[EXIT], 0).is_err()), (Ok((0, 1)), true));
    }

    #[test]
    fn a_frame_starts_empty_again() {
        let mut frame = Frame::default();
        frame.write(STACK + 100, 8).unwrap().fill(9);
        frame.write(HEAP + 5, 3).unwrap().fill(9);
        assert!(frame.write(HEAP + HEAP_SIZE as u64 - 1, 2).is_err() && frame.write(STACK - 1, 1).is_err());
        frame.clear();
        assert!(frame.stack.iter().chain(&frame.heap).all(|&b| b == 0));
    }
}
