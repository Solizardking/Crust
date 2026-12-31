//! Ed25519 with the strict rule of Agave, eight signatures side by side.
//!
//! This is no batch verification: every signature has its own equation and its own answer. The eight lanes only share the instructions
//! (AVX-512 IFMA). A lane says yes when `s < L`, the key is a point that is not of small order, and the encoding of `[s]B - [k]A` is
//! exactly `R` and not of small order. That is what `verify_strict` of `ed25519-dalek` asks; that `R` can be unpacked follows from it being
//! the encoding of a point. Whatever a lane does not accept goes to `verify_strict`, and that answer counts. So does everything on a processor
//! without these instructions.
//!
//! Traders sign many times, so each key keeps a table of multiples of -A and of -A times 2^(256 / SPLIT), and so on. That leaves fewer
//! doublings. The scalars are used as the integers that they are, so the sum is the same point, also for a key with a part of small order.
use crate::corpus::{Block, ByKey, Key, R};
#[cfg(target_arch = "x86_64")]
use curve25519_dalek::constants::{ED25519_BASEPOINT_COMPRESSED, EIGHT_TORSION};
use curve25519_dalek::Scalar;
use ed25519_dalek::{Signature, VerifyingKey};
use std::collections::HashMap;
use std::hash::BuildHasherDefault;

const WRONG: &str = "a wrong signature";

/// Into how many parts each scalar is cut.
const SPLIT: usize = 2;
/// How many digits of 4 bits each part has.
const STEPS: usize = 64 / SPLIT;
/// A point (x, y) as an addition wants it: five limbs each of y + x, y - x and 2dxy.
#[derive(Clone, Copy)]
#[repr(align(64))]
struct Entry([u64; 16]);
/// 0 to 8 times a point, for each part of the scalar.
type Table = [[Entry; 9]; SPLIT];
static NEUTRAL: Table = [[Entry([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]); 9]; SPLIT];

/// A key that was unpacked before, and the place of its table if the lanes can use it.
#[derive(Clone, Copy)]
struct Known {
    key: VerifyingKey,
    table: Option<u32>,
}

/// Checks signatures, and remembers keys.
pub struct Checker {
    keys: HashMap<Key, Known, BuildHasherDefault<ByKey>>,
    tables: Vec<Table>,
    lanes: bool,
    /// How many signatures the lanes did not accept.
    pub asked_again: u64,
}

struct Job<'a> {
    key: VerifyingKey,
    table: Option<&'a Table>,
    message: &'a [u8],
    signature: &'a [u8; 64],
}

impl Checker {
    pub fn new(lanes: bool) -> Checker {
        Checker { keys: HashMap::default(), tables: vec![], lanes: lanes && can(), asked_again: 0 }
    }

    /// Every signature of every transaction of a block.
    pub fn check(&mut self, block: &Block) -> R<()> {
        self.check_part(block, 0, 1)
    }

    /// The signatures whose keys belong to one of `parts` parts. All parts together are all signatures, and no key belongs to two.
    pub fn check_part(&mut self, block: &Block, part: usize, parts: usize) -> R<()> {
        let mine = |key: &Key| (u16::from_le_bytes([key[1], key[2]]) as usize * parts) >> 16 == part;
        let all = || block.transactions.iter().flat_map(|tx| (0..tx.signers).map(move |n| (tx, n))).filter(|(tx, n)| mine(tx.key(&block.raw, *n)));
        self.learn(all().map(|(tx, n)| tx.key(&block.raw, n)))?;
        let mut jobs = Vec::with_capacity(block.transactions.len() / parts + 64);
        for (tx, n) in all() {
            let key = self.keys[tx.key(&block.raw, n)];
            jobs.push(Job {
                key: key.key, table: key.table.map(|n| &self.tables[n as usize]), message: &block.raw[tx.message.clone()],
                signature: block.raw[tx.signatures + 64 * n..][..64].try_into().unwrap(),
            });
        }
        let good = if self.lanes { answers(&jobs) } else { vec![false; jobs.len()] };
        for (job, _) in jobs.iter().zip(good).filter(|(_, good)| !good) {
            self.asked_again += self.lanes as u64;
            job.key.verify_strict(job.message, &Signature::from_bytes(job.signature)).map_err(|_| WRONG)?;
        }
        Ok(())
    }

    /// Unpacks the keys that are new. One that is no point, or of small order, ends it.
    fn learn<'a>(&mut self, all: impl Iterator<Item = &'a Key>) -> R<()> {
        let mut new = vec![];
        for raw in all {
            if !self.keys.contains_key(raw) {
                let key = VerifyingKey::from_bytes(raw).ok().filter(|k| !k.is_weak()).ok_or(WRONG)?;
                self.keys.insert(*raw, Known { key, table: None });
                new.push(*raw);
            }
        }
        for some in new.chunks(8).filter(|_| self.lanes) {
            for (raw, table) in some.iter().zip(tables(&std::array::from_fn(|n| some[n % some.len()]))) {
                if let Some(table) = table {
                    self.keys.get_mut(raw).unwrap().table = Some(self.tables.len() as u32);
                    self.tables.push(table);
                }
            }
        }
        Ok(())
    }
}

/// `value` as digits of `BITS` bits, each from `-2^(BITS-1)` to `2^(BITS-1)`. It has to be less than 2^253.
#[cfg_attr(not(target_arch = "x86_64"), allow(dead_code))]
fn digits<const BITS: usize, const COUNT: usize>(value: &[u8; 32]) -> [i16; COUNT] {
    let (half, mut carry) = (1i16 << (BITS - 1), 0);
    std::array::from_fn(|n| {
        let raw = (value[n * BITS / 8] >> (n * BITS % 8)) as i16 & ((1 << BITS) - 1);
        let digit = raw + carry;
        carry = (digit > half) as i16;
        digit - (carry << BITS)
    })
}

#[cfg(not(target_arch = "x86_64"))]
pub fn can() -> bool {
    false
}
#[cfg(not(target_arch = "x86_64"))]
fn tables(_: &[Key; 8]) -> Vec<Option<Table>> {
    vec![None; 8]
}
#[cfg(not(target_arch = "x86_64"))]
fn answers(jobs: &[Job]) -> Vec<bool> {
    vec![false; jobs.len()]
}

#[cfg(target_arch = "x86_64")]
pub fn can() -> bool {
    is_x86_feature_detected!("avx512f") && is_x86_feature_detected!("avx512ifma")
}
/// The tables of eight keys. Nothing for one of small order, or whose encoding is not the one that `lanes::pack` would give.
#[cfg(target_arch = "x86_64")]
fn tables(raw: &[Key; 8]) -> Vec<Option<Table>> {
    // SAFETY: only reached after `can` found the instructions.
    let found = unsafe { lanes::tables(raw) };
    found.into_iter().zip(raw).map(|(table, raw)| table.filter(|_| !SMALL.contains(raw))).collect()
}
/// Which signatures are good. A "no" is not final.
#[cfg(target_arch = "x86_64")]
fn answers(jobs: &[Job]) -> Vec<bool> {
    let mut found = Vec::with_capacity(jobs.len());
    for some in jobs.chunks(8 * 64) {
        let mut sums = vec![];
        for eight in some.chunks(8) {
            let (mut s, mut k, mut tables) = ([[0i16; 32]; 8], [[0i16; 64]; 8], [&NEUTRAL; 8]);
            let none: [&[u8]; 3] = [&[]; 3];
            // SAFETY: only reached after `can` found the instructions.
            let hashes = unsafe { lanes::sha512(&std::array::from_fn(|n| eight.get(n).map_or(none, |j| [&j.signature[..32], j.key.as_bytes(), j.message]))) };
            for (n, job) in eight.iter().enumerate() {
                let scalar: Option<Scalar> = Scalar::from_canonical_bytes(job.signature[32..].try_into().unwrap()).into();
                let ready = job.table.zip(scalar);
                if let Some((table, scalar)) = ready {
                    tables[n] = table;
                    s[n] = digits::<8, 32>(scalar.as_bytes());
                    k[n] = digits::<4, 64>(Scalar::from_bytes_mod_order_wide(&hashes[n]).as_bytes());
                }
                found.push(ready.is_some());
            }
            // SAFETY: as above.
            sums.push(unsafe { lanes::equation(&tables, &s, &k) });
        }
        // SAFETY: as above.
        let packed = unsafe { lanes::pack(&sums) };
        let first = found.len() - some.len();
        for ((good, job), r) in found[first..].iter_mut().zip(some).zip(packed.iter().flatten()) {
            *good &= r[..] == job.signature[..32] && !SMALL.contains(r);
        }
    }
    found
}

/// The encodings of the eight points of small order.
#[cfg(target_arch = "x86_64")]
static SMALL: std::sync::LazyLock<[Key; 8]> = std::sync::LazyLock::new(|| EIGHT_TORSION.map(|p| p.compress().0));

/// Eight times the same arithmetic modulo p = 2^255 - 19. A number has five limbs of 51 bits.
///
/// Every limb of a factor (`Fe`) is less than 2^51 + 2^16. The multiplier takes 52 bits of it, so nothing is lost. A product before its carries
/// (`Wide`) has limbs below 2^59: some can be added or taken away, and one `carry` brings the sum back below the first bound.
#[cfg(target_arch = "x86_64")]
mod lanes {
    use super::*;
    use std::arch::x86_64::*;
    use std::sync::LazyLock;

    const MASK: u64 = (1 << 51) - 1;
    type V = __m512i;
    #[derive(Clone, Copy)]
    struct Fe([V; 5]);
    #[derive(Clone, Copy)]
    struct Wide([V; 5]);
    #[derive(Clone, Copy)]
    pub struct Point {
        x: Fe,
        y: Fe,
        z: Fe,
        t: Fe,
    }
    /// `Entry` in eight lanes.
    #[derive(Clone, Copy)]
    struct Ready([Fe; 3]);

    fn vector(value: [u64; 8]) -> V {
        // SAFETY: both types are 64 bytes, and any bits are a value of either.
        unsafe { std::mem::transmute(value) }
    }
    fn numbers(value: V) -> [u64; 8] {
        // SAFETY: as above.
        unsafe { std::mem::transmute(value) }
    }

    impl Fe {
        fn load(value: [[u64; 5]; 8]) -> Fe {
            Fe(std::array::from_fn(|limb| vector(std::array::from_fn(|lane| value[lane][limb]))))
        }
        fn small(value: u64) -> Fe {
            Self::load([[value, 0, 0, 0, 0]; 8])
        }

        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn add(&self, o: &Fe) -> Fe {
            let (a, b) = (&self.0, &o.0);
            Wide([_mm512_add_epi64(a[0], b[0]), _mm512_add_epi64(a[1], b[1]), _mm512_add_epi64(a[2], b[2]), _mm512_add_epi64(a[3], b[3]), _mm512_add_epi64(a[4], b[4])]).carry()
        }
        /// Adds 2p first, so that no limb goes below zero.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn sub(&self, o: &Fe) -> Fe {
            let (a, b) = (&self.0, &o.0);
            let (first, other) = (_mm512_set1_epi64((1 << 52) - 38), _mm512_set1_epi64((1 << 52) - 2));
            let one = |n: usize, p: V| _mm512_sub_epi64(_mm512_add_epi64(a[n], p), b[n]);
            Wide([one(0, first), one(1, other), one(2, other), one(3, other), one(4, other)]).carry()
        }

        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn mul(&self, o: &Fe) -> Fe {
            self.times(o).carry()
        }
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn square(&self) -> Fe {
            self.squared().carry()
        }
        /// The low half of `a_i * b_j` belongs to limb i + j. The high half counts 2^52, which is twice limb i + j + 1.
        /// Every line is written out, because the compiler does not keep the sums of a loop in registers.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn times(&self, o: &Fe) -> Wide {
            let ([a0, a1, a2, a3, a4], [b0, b1, b2, b3, b4], zero) = (self.0, o.0, _mm512_setzero_si512());
            macro_rules! sum {
                ($half:ident: $first:ident $second:ident $(, $a:ident $b:ident)*) => {{
                    let sum = $half(zero, $first, $second);
                    $(let sum = $half(sum, $a, $b);)*
                    sum
                }};
            }
            let low = [
                sum!(_mm512_madd52lo_epu64: a0 b0),
                sum!(_mm512_madd52lo_epu64: a0 b1, a1 b0),
                sum!(_mm512_madd52lo_epu64: a0 b2, a1 b1, a2 b0),
                sum!(_mm512_madd52lo_epu64: a0 b3, a1 b2, a2 b1, a3 b0),
                sum!(_mm512_madd52lo_epu64: a0 b4, a1 b3, a2 b2, a3 b1, a4 b0),
                sum!(_mm512_madd52lo_epu64: a1 b4, a2 b3, a3 b2, a4 b1),
                sum!(_mm512_madd52lo_epu64: a2 b4, a3 b3, a4 b2),
                sum!(_mm512_madd52lo_epu64: a3 b4, a4 b3),
                sum!(_mm512_madd52lo_epu64: a4 b4),
            ];
            let high = [
                sum!(_mm512_madd52hi_epu64: a0 b0),
                sum!(_mm512_madd52hi_epu64: a0 b1, a1 b0),
                sum!(_mm512_madd52hi_epu64: a0 b2, a1 b1, a2 b0),
                sum!(_mm512_madd52hi_epu64: a0 b3, a1 b2, a2 b1, a3 b0),
                sum!(_mm512_madd52hi_epu64: a0 b4, a1 b3, a2 b2, a3 b1, a4 b0),
                sum!(_mm512_madd52hi_epu64: a1 b4, a2 b3, a3 b2, a4 b1),
                sum!(_mm512_madd52hi_epu64: a2 b4, a3 b3, a4 b2),
                sum!(_mm512_madd52hi_epu64: a3 b4, a4 b3),
                sum!(_mm512_madd52hi_epu64: a4 b4),
            ];
            Self::fold(low, high)
        }
        /// The same with a = b: products of two different limbs are there twice.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn squared(&self) -> Wide {
            let ([a0, a1, a2, a3, a4], zero) = (self.0, _mm512_setzero_si512());
            macro_rules! sum {
                ($half:ident: $($a:ident $b:ident),* ; $($c:ident)?) => {{
                    let sum = zero;
                    $(let sum = $half(sum, $a, $b);)*
                    let sum = _mm512_add_epi64(sum, sum);
                    $(let sum = $half(sum, $c, $c);)?
                    sum
                }};
            }
            let low = [
                sum!(_mm512_madd52lo_epu64: ; a0),
                sum!(_mm512_madd52lo_epu64: a0 a1 ; ),
                sum!(_mm512_madd52lo_epu64: a0 a2 ; a1),
                sum!(_mm512_madd52lo_epu64: a0 a3, a1 a2 ; ),
                sum!(_mm512_madd52lo_epu64: a0 a4, a1 a3 ; a2),
                sum!(_mm512_madd52lo_epu64: a1 a4, a2 a3 ; ),
                sum!(_mm512_madd52lo_epu64: a2 a4 ; a3),
                sum!(_mm512_madd52lo_epu64: a3 a4 ; ),
                sum!(_mm512_madd52lo_epu64: ; a4),
            ];
            let high = [
                sum!(_mm512_madd52hi_epu64: ; a0),
                sum!(_mm512_madd52hi_epu64: a0 a1 ; ),
                sum!(_mm512_madd52hi_epu64: a0 a2 ; a1),
                sum!(_mm512_madd52hi_epu64: a0 a3, a1 a2 ; ),
                sum!(_mm512_madd52hi_epu64: a0 a4, a1 a3 ; a2),
                sum!(_mm512_madd52hi_epu64: a1 a4, a2 a3 ; ),
                sum!(_mm512_madd52hi_epu64: a2 a4 ; a3),
                sum!(_mm512_madd52hi_epu64: a3 a4 ; ),
                sum!(_mm512_madd52hi_epu64: ; a4),
            ];
            Self::fold(low, high)
        }
        /// `low[n]` belongs to limb n and `high[n]` to limb n + 1. A low half is below 2^52 and twice a high one below 2^51 + 2^18. The largest
        /// sum is that of limb 0: less than (1 + 19 * (4 + 5 / 2)) * 2^52 and a little, so less than 2^59.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn fold(low: [V; 9], high: [V; 9]) -> Wide {
            let whole = |n: usize| _mm512_add_epi64(low[n], _mm512_slli_epi64::<1>(high[n - 1]));
            Wide([
                _mm512_add_epi64(low[0], nineteen(whole(5))), _mm512_add_epi64(whole(1), nineteen(whole(6))), _mm512_add_epi64(whole(2), nineteen(whole(7))),
                _mm512_add_epi64(whole(3), nineteen(whole(8))), _mm512_add_epi64(whole(4), nineteen(_mm512_slli_epi64::<1>(high[8]))),
            ])
        }

        #[target_feature(enable = "avx512f,avx512ifma")]
        fn squares(&self, count: usize) -> Fe {
            let mut r = *self;
            for _ in 0..count {
                r = r.square();
            }
            r
        }
        /// To the powers 2^250 - 1 and 11.
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn powers(&self) -> (Fe, Fe) {
            let two = self.square();
            let nine = two.squares(2).mul(self);
            let eleven = nine.mul(&two);
            let b5 = eleven.square().mul(&nine);
            let b10 = b5.squares(5).mul(&b5);
            let b20 = b10.squares(10).mul(&b10);
            let b50 = b20.squares(20).mul(&b20).squares(10).mul(&b10);
            let b100 = b50.squares(50).mul(&b50);
            (b100.squares(100).mul(&b100).squares(50).mul(&b50), eleven)
        }
        /// To the power p - 2 = 2^255 - 21.
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn invert(&self) -> Fe {
            let (b250, eleven) = self.powers();
            b250.squares(5).mul(&eleven)
        }
        /// To the power (p - 5) / 8 = 2^252 - 3.
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn root_power(&self) -> Fe {
            self.powers().0.squares(2).mul(self)
        }

        /// The one form of each number that is less than p, as 32 bytes.
        fn bytes(&self) -> [Key; 8] {
            let limbs = self.0.map(numbers);
            std::array::from_fn(|lane| {
                let mut l: [u64; 5] = std::array::from_fn(|n| limbs[n][lane]);
                for _ in 0..2 {
                    for n in 0..5 {
                        let up = l[n] >> 51;
                        l[n] &= MASK;
                        l[(n + 1) % 5] += if n == 4 { 19 * up } else { up };
                    }
                }
                // Now it is less than 2^255 + 2^51, and one or no p has to go: exactly when adding 19 reaches bit 255.
                let over = l.iter().fold(19, |up, limb| (limb + up) >> 51);
                l[0] += 19 * over;
                for n in 0..4 {
                    l[n + 1] += l[n] >> 51;
                    l[n] &= MASK;
                }
                l[4] &= MASK;
                let words = [l[0] | l[1] << 51, l[1] >> 13 | l[2] << 38, l[2] >> 26 | l[3] << 25, l[3] >> 39 | l[4] << 12];
                let mut raw = [0; 32];
                raw.chunks_exact_mut(8).zip(words).for_each(|(r, w)| r.copy_from_slice(&w.to_le_bytes()));
                raw
            })
        }
        /// The lower 255 bits.
        fn read(raw: &[Key; 8]) -> Fe {
            Self::load(raw.map(|raw| {
                let w: [u64; 4] = std::array::from_fn(|n| u64::from_le_bytes(raw[8 * n..8 * n + 8].try_into().unwrap()));
                [w[0] & MASK, (w[0] >> 51 | w[1] << 13) & MASK, (w[1] >> 38 | w[2] << 26) & MASK, (w[2] >> 25 | w[3] << 39) & MASK, w[3] >> 12 & MASK]
            }))
        }
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn choose(&self, which: __mmask8, other: &Fe) -> Fe {
            let (a, b) = (&self.0, &other.0);
            Fe([_mm512_mask_mov_epi64(a[0], which, b[0]), _mm512_mask_mov_epi64(a[1], which, b[1]), _mm512_mask_mov_epi64(a[2], which, b[2]),
                _mm512_mask_mov_epi64(a[3], which, b[3]), _mm512_mask_mov_epi64(a[4], which, b[4])])
        }
    }

    #[inline]
    #[target_feature(enable = "avx512f,avx512ifma")]
    fn nineteen(x: V) -> V {
        _mm512_add_epi64(_mm512_add_epi64(x, _mm512_slli_epi64::<1>(x)), _mm512_slli_epi64::<4>(x))
    }

    impl Wide {
        /// No sum in this file has a limb of 2^62 + 2^60 or more. Then at most 2^11 + 2^9 goes up, and 19 times that is less than 2^16.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn carry(&self) -> Fe {
            let (r, mask) = (&self.0, _mm512_set1_epi64(MASK as i64));
            let up = |n: usize| _mm512_srli_epi64::<51>(r[n]);
            let low = |n: usize| _mm512_and_si512(r[n], mask);
            Fe([_mm512_add_epi64(low(0), nineteen(up(4))), _mm512_add_epi64(low(1), up(0)), _mm512_add_epi64(low(2), up(1)), _mm512_add_epi64(low(3), up(2)), _mm512_add_epi64(low(4), up(3))])
        }
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn plus(&self, o: &Wide) -> Wide {
            let (a, b) = (&self.0, &o.0);
            Wide([_mm512_add_epi64(a[0], b[0]), _mm512_add_epi64(a[1], b[1]), _mm512_add_epi64(a[2], b[2]), _mm512_add_epi64(a[3], b[3]), _mm512_add_epi64(a[4], b[4])])
        }
        /// Adds 2^11 p, whose limbs are almost 2^62. What is taken away has to be less.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn minus(&self, o: &Wide) -> Wide {
            let (a, b) = (&self.0, &o.0);
            let (first, other) = (_mm512_set1_epi64((1 << 62) - (19 << 11)), _mm512_set1_epi64((1 << 62) - (1 << 11)));
            let one = |n: usize, p: V| _mm512_sub_epi64(_mm512_add_epi64(a[n], p), b[n]);
            Wide([one(0, first), one(1, other), one(2, other), one(3, other), one(4, other)])
        }
    }

    impl Point {
        /// Good for every point, also for the neutral one. `t` is only right if `with_t` is set.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn double(&self, with_t: bool) -> Point {
            let (a, b, xy, z) = (self.x.squared(), self.y.squared(), self.x.times(&self.y), self.z.squared());
            // -2xy, a - b, 2z + a - b and a + b, all with the other sign, which cancels in the products
            let (e, g) = (xy.plus(&xy).carry(), b.minus(&a).carry());
            let f = b.minus(&a.plus(&z).plus(&z)).carry();
            let h = Wide([_mm512_setzero_si512(); 5]).minus(&a.plus(&b)).carry();
            Point { x: e.mul(&f), y: g.mul(&h), z: f.mul(&g), t: if with_t { e.mul(&h) } else { self.t } }
        }
        /// The formula of Hisil and others for a = -1. It has no exceptions, as d is no square.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn add(&self, o: &Ready, with_t: bool) -> Point {
            let [plus, minus, t] = &o.0;
            let (a, b) = (self.y.sub(&self.x).times(minus), self.y.add(&self.x).times(plus));
            let (c, d) = (self.t.times(t), Wide(self.z.0));
            let d = d.plus(&d);
            let (e, f, g, h) = (b.minus(&a).carry(), d.minus(&c).carry(), d.plus(&c).carry(), b.plus(&a).carry());
            Point { x: e.mul(&f), y: g.mul(&h), z: f.mul(&g), t: if with_t { e.mul(&h) } else { self.t } }
        }
    }

    impl Ready {
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn of(x: &Fe, y: &Fe, d2: &Fe) -> Ready {
            Ready([y.add(x), y.sub(x), x.mul(y).mul(d2)])
        }
        /// One entry for each lane, the negative of the point in the lanes of `which`.
        #[inline]
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn load(entries: [&Entry; 8], which: __mmask8) -> Ready {
            let half = |from: usize| turn(entries.map(|e| vector(e.0[from..from + 8].try_into().unwrap())));
            let ([a0, a1, a2, a3, a4, b0, b1, b2], [b3, b4, c0, c1, c2, c3, c4, _]) = (half(0), half(8));
            let (plus, minus, t) = (Fe([a0, a1, a2, a3, a4]), Fe([b0, b1, b2, b3, b4]), Fe([c0, c1, c2, c3, c4]));
            Ready([plus.choose(which, &minus), minus.choose(which, &plus), t.choose(which, &Fe::small(0).sub(&t))])
        }
    }

    /// Rows become columns.
    #[inline]
    #[target_feature(enable = "avx512f,avx512ifma")]
    fn turn(r: [V; 8]) -> [V; 8] {
        let two = |a: V, b: V| (_mm512_unpacklo_epi64(a, b), _mm512_unpackhi_epi64(a, b));
        let ((a0, a1), (a2, a3), (a4, a5), (a6, a7)) = (two(r[0], r[1]), two(r[2], r[3]), two(r[4], r[5]), two(r[6], r[7]));
        let four = |a: V, b: V| (_mm512_shuffle_i64x2::<0x88>(a, b), _mm512_shuffle_i64x2::<0xdd>(a, b));
        let ((b0, b2), (b1, b3), (b4, b6), (b5, b7)) = (four(a0, a2), four(a1, a3), four(a4, a6), four(a5, a7));
        let ((c0, c4), (c1, c5), (c2, c6), (c3, c7)) = (four(b0, b4), four(b1, b5), four(b2, b6), four(b3, b7));
        [c0, c1, c2, c3, c4, c5, c6, c7]
    }

    /// The inverse of each number, for one inversion and three products each. In a lane with a zero they are all wrong.
    #[target_feature(enable = "avx512f,avx512ifma")]
    fn inverses(all: &[Fe]) -> Vec<Fe> {
        let mut found = Vec::with_capacity(all.len());
        let mut product = Fe::small(1);
        for z in all {
            found.push(product);
            product = product.mul(z);
        }
        let mut rest = product.invert();
        for (z, before) in all.iter().zip(&mut found).rev() {
            *before = before.mul(&rest);
            rest = rest.mul(z);
        }
        found
    }

    /// The encodings of points. No z may be zero, and none is, because the formulas have no exceptions.
    #[target_feature(enable = "avx512f,avx512ifma")]
    pub fn pack(points: &[Point]) -> Vec<[Key; 8]> {
        let ones = inverses(&points.iter().map(|p| p.z).collect::<Vec<_>>());
        points.iter().zip(ones).map(|(p, one)| {
            let (x, mut y) = (p.x.mul(&one).bytes(), p.y.mul(&one).bytes());
            y.iter_mut().zip(x).for_each(|(y, x)| y[31] |= x[0] << 7);
            y
        }).collect()
    }

    /// d of the curve, and a root of -1.
    static CURVE: LazyLock<(Fe, Fe)> = LazyLock::new(|| {
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn make() -> (Fe, Fe) {
            let two = Fe::small(2);
            (Fe::small(0).sub(&Fe::small(121665)).mul(&Fe::small(121666).invert()), two.root_power().square().mul(&two))
        }
        // SAFETY: only used by functions that need the same instructions.
        unsafe { make() }
    });

    /// The coordinates of points from their encodings, and whether there is such a point and `pack` gives this encoding.
    #[target_feature(enable = "avx512f,avx512ifma")]
    fn unpack(raw: &[Key; 8]) -> (Fe, Fe, [bool; 8]) {
        let (d, i) = &*CURVE;
        let (y, one) = (Fe::read(raw), Fe::small(1));
        let u = y.square().sub(&one);
        let v = y.square().mul(d).add(&one);
        // A root of u / v, or of that times -1.
        let v3 = v.square().mul(&v);
        let x = u.mul(&v3).mul(&v3.square().mul(&v).mul(&u).root_power());
        let turned = x.mul(i);
        let (right, want) = (x.square().mul(&v).bytes(), u.bytes());
        let mut which = 0;
        for n in 0..8 {
            which |= ((right[n] != want[n]) as u8) << n;
        }
        let x = x.choose(which, &turned);
        let mut other = 0;
        for (n, x) in x.bytes().iter().enumerate() {
            other |= ((x[0] ^ raw[n][31] >> 7) & 1) << n;
        }
        let x = x.choose(other, &Fe::small(0).sub(&x));
        // Where there is no root, or where the encoding was another one of the same point, this is not what came in.
        let (right, again) = (x.square().mul(&v).bytes(), pack(&[Point { x, y, z: one, t: one }])[0]);
        (x, y, std::array::from_fn(|lane| right[lane] == want[lane] && again[lane] == raw[lane]))
    }

    /// 0 to `count - 1` times the point (x, y), then the same for that point times 2^(4 STEPS), and so on.
    #[target_feature(enable = "avx512f,avx512ifma")]
    fn multiples(x: Fe, y: Fe, count: usize) -> Vec<Ready> {
        let (zero, one, d2) = (Fe::small(0), Fe::small(1), CURVE.0.add(&CURVE.0));
        let mut starts = vec![Point { x, y, z: one, t: x.mul(&y) }];
        for n in 1..SPLIT {
            let mut p = starts[n - 1];
            for _ in 0..4 * STEPS {
                p = p.double(true);
            }
            starts.push(p);
        }
        // Points with z = 1, as an addition wants its second one
        let flat = |all: &[Point]| -> Vec<Ready> {
            let ones = inverses(&all.iter().map(|p| p.z).collect::<Vec<_>>());
            all.iter().zip(ones).map(|(p, one)| Ready::of(&p.x.mul(&one), &p.y.mul(&one), &d2)).collect()
        };
        let mut all = Vec::with_capacity(SPLIT * count);
        for (start, first) in starts.iter().zip(flat(&starts)) {
            all.extend([Point { x: zero, y: one, z: one, t: zero }, *start]);
            for _ in 2..count {
                all.push(all[all.len() - 1].add(&first, true));
            }
        }
        flat(&all)
    }
    fn entry(from: &[[[u64; 8]; 5]; 3], lane: usize) -> Entry {
        Entry(std::array::from_fn(|n| if n < 15 { from[n / 5][n % 5][lane] } else { 0 }))
    }

    #[target_feature(enable = "avx512f,avx512ifma")]
    pub fn tables(raw: &[Key; 8]) -> Vec<Option<Table>> {
        let (x, y, good) = unpack(raw);
        let all: Vec<_> = multiples(Fe::small(0).sub(&x), y, 9).iter().map(|r| r.0.map(|f| f.0.map(numbers))).collect();
        (0..8).map(|lane| good[lane].then(|| std::array::from_fn(|part| std::array::from_fn(|n| entry(&all[9 * part + n], lane))))).collect()
    }

    /// 0 to 128 times the base point, for each part of the scalar.
    static BASE: LazyLock<Vec<Entry>> = LazyLock::new(|| {
        #[target_feature(enable = "avx512f,avx512ifma")]
        fn make() -> Vec<Entry> {
            let (x, y, good) = unpack(&[ED25519_BASEPOINT_COMPRESSED.0; 8]);
            assert!(good[0]);
            multiples(x, y, 129).iter().map(|r| entry(&r.0.map(|f| f.0.map(numbers)), 0)).collect()
        }
        // SAFETY: only used by functions that need the same instructions.
        unsafe { make() }
    });

    /// `[s]B - [k]A`, with the table of each A. `s` has digits of 8 bits, `k` of 4.
    #[target_feature(enable = "avx512f,avx512ifma")]
    pub fn equation(tables: &[&Table; 8], s: &[[i16; 32]; 8], k: &[[i16; 64]; 8]) -> Point {
        let base: &[Entry] = &BASE;
        let mut r = Point { x: Fe::small(0), y: Fe::small(1), z: Fe::small(1), t: Fe::small(0) };
        for n in (0..STEPS).rev() {
            if n != STEPS - 1 {
                r = r.double(false).double(false).double(false).double(true);
            }
            for part in 0..SPLIT {
                let digit = |lane: usize| k[lane][part * STEPS + n];
                let minus = (0..8).fold(0, |m, lane| m | ((digit(lane) < 0) as u8) << lane);
                r = r.add(&Ready::load(std::array::from_fn(|lane| &tables[lane][part][digit(lane).unsigned_abs() as usize]), minus), n % 2 == 0 || part + 1 < SPLIT);
            }
            for part in 0..if n % 2 == 0 { SPLIT } else { 0 } {
                let digit = |lane: usize| s[lane][(part * STEPS + n) / 2];
                let minus = (0..8).fold(0, |m, lane| m | ((digit(lane) < 0) as u8) << lane);
                r = r.add(&Ready::load(std::array::from_fn(|lane| &base[129 * part + digit(lane).unsigned_abs() as usize]), minus), part + 1 < SPLIT);
            }
        }
        r
    }

    /// The first bits of the square roots of the first 8 primes, and of the cube roots of the first 80.
    const START: [u64; 8] = [
        0x6a09e667f3bcc908, 0xbb67ae8584caa73b, 0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1, 0x510e527fade682d1, 0x9b05688c2b3e6c1f, 0x1f83d9abfb41bd6b, 0x5be0cd19137e2179,
    ];
    const ROUND: [u64; 80] = [
        0x428a2f98d728ae22, 0x7137449123ef65cd, 0xb5c0fbcfec4d3b2f, 0xe9b5dba58189dbbc, 0x3956c25bf348b538, 0x59f111f1b605d019, 0x923f82a4af194f9b, 0xab1c5ed5da6d8118,
        0xd807aa98a3030242, 0x12835b0145706fbe, 0x243185be4ee4b28c, 0x550c7dc3d5ffb4e2, 0x72be5d74f27b896f, 0x80deb1fe3b1696b1, 0x9bdc06a725c71235, 0xc19bf174cf692694,
        0xe49b69c19ef14ad2, 0xefbe4786384f25e3, 0x0fc19dc68b8cd5b5, 0x240ca1cc77ac9c65, 0x2de92c6f592b0275, 0x4a7484aa6ea6e483, 0x5cb0a9dcbd41fbd4, 0x76f988da831153b5,
        0x983e5152ee66dfab, 0xa831c66d2db43210, 0xb00327c898fb213f, 0xbf597fc7beef0ee4, 0xc6e00bf33da88fc2, 0xd5a79147930aa725, 0x06ca6351e003826f, 0x142929670a0e6e70,
        0x27b70a8546d22ffc, 0x2e1b21385c26c926, 0x4d2c6dfc5ac42aed, 0x53380d139d95b3df, 0x650a73548baf63de, 0x766a0abb3c77b2a8, 0x81c2c92e47edaee6, 0x92722c851482353b,
        0xa2bfe8a14cf10364, 0xa81a664bbc423001, 0xc24b8b70d0f89791, 0xc76c51a30654be30, 0xd192e819d6ef5218, 0xd69906245565a910, 0xf40e35855771202a, 0x106aa07032bbd1b8,
        0x19a4c116b8d2d0c8, 0x1e376c085141ab53, 0x2748774cdf8eeb99, 0x34b0bcb5e19b48a8, 0x391c0cb3c5c95a63, 0x4ed8aa4ae3418acb, 0x5b9cca4f7763e373, 0x682e6ff3d6b2b8a3,
        0x748f82ee5defb2fc, 0x78a5636f43172f60, 0x84c87814a1f0ab72, 0x8cc702081a6439ec, 0x90befffa23631e28, 0xa4506cebde82bde9, 0xbef9a3f7b2c67915, 0xc67178f2e372532b,
        0xca273eceea26619c, 0xd186b8c721c0c207, 0xeada7dd6cde0eb1e, 0xf57d4f7fee6ed178, 0x06f067aa72176fba, 0x0a637dc5a2c898a6, 0x113f9804bef90dae, 0x1b710b35131c471b,
        0x28db77f523047d84, 0x32caab7b40c72493, 0x3c9ebe0a15c9bebc, 0x431d67c49c100d4c, 0x4cc5d4becb3e42b6, 0x597f299cfc657e2a, 0x5fcb6fab3ad6faec, 0x6c44198c4a475817,
    ];

    /// SHA-512 of eight messages, each in three parts.
    #[target_feature(enable = "avx512f,avx512ifma")]
    pub fn sha512(messages: &[[&[u8]; 3]; 8]) -> [[u8; 64]; 8] {
        // A message, the bit 1, zeros, and its length in bits in the last 16 bytes of a block
        let padded: [Vec<u8>; 8] = std::array::from_fn(|n| {
            let mut all = messages[n].concat();
            let bits = 8 * all.len() as u128;
            all.push(0x80);
            all.resize((all.len() + 16).next_multiple_of(128) - 16, 0);
            all.extend_from_slice(&bits.to_be_bytes());
            all
        });
        let set = |x: u64| _mm512_set1_epi64(x as i64);
        let mut state = START.map(set);
        for block in 0..padded.iter().map(|m| m.len() / 128).max().unwrap() {
            let live = (0..8).fold(0u8, |m, n| m | ((padded[n].len() > 128 * block) as u8) << n);
            let word = |n: usize, at: usize| padded[n].get(128 * block + 8 * at..).and_then(|w| w.first_chunk()).map_or(0, |w| u64::from_be_bytes(*w));
            let mut w: [V; 16] = std::array::from_fn(|at| vector(std::array::from_fn(|n| word(n, at))));
            let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h] = state;
            for (n, &constant) in ROUND.iter().enumerate() {
                let i = n % 16;
                if n >= 16 {
                    let (x, y) = (w[(i + 1) % 16], w[(i + 14) % 16]);
                    let x = _mm512_ternarylogic_epi64::<0x96>(_mm512_ror_epi64::<1>(x), _mm512_ror_epi64::<8>(x), _mm512_srli_epi64::<7>(x));
                    let y = _mm512_ternarylogic_epi64::<0x96>(_mm512_ror_epi64::<19>(y), _mm512_ror_epi64::<61>(y), _mm512_srli_epi64::<6>(y));
                    w[i] = _mm512_add_epi64(_mm512_add_epi64(w[i], x), _mm512_add_epi64(w[(i + 9) % 16], y));
                }
                let big = _mm512_ternarylogic_epi64::<0x96>(_mm512_ror_epi64::<14>(e), _mm512_ror_epi64::<18>(e), _mm512_ror_epi64::<41>(e));
                let one = _mm512_add_epi64(_mm512_add_epi64(h, big), _mm512_add_epi64(_mm512_ternarylogic_epi64::<0xca>(e, f, g), _mm512_add_epi64(set(constant), w[i])));
                let big = _mm512_ternarylogic_epi64::<0x96>(_mm512_ror_epi64::<28>(a), _mm512_ror_epi64::<34>(a), _mm512_ror_epi64::<39>(a));
                let two = _mm512_add_epi64(big, _mm512_ternarylogic_epi64::<0xe8>(a, b, c));
                (h, g, f, e, d, c, b, a) = (g, f, e, _mm512_add_epi64(d, one), c, b, a, _mm512_add_epi64(one, two));
            }
            for (have, new) in state.iter_mut().zip([a, b, c, d, e, f, g, h]) {
                *have = _mm512_mask_add_epi64(*have, live, *have, new);
            }
        }
        let state = state.map(numbers);
        std::array::from_fn(|n| std::array::from_fn(|at| state[at / 8][n].to_be_bytes()[at % 8]))
    }

    #[cfg(test)]
    pub mod tests {
        use super::*;

        /// Field operations against plain long arithmetic, also with the largest limbs that may occur.
        #[target_feature(enable = "avx512f,avx512ifma")]
        pub fn field(next: &mut dyn FnMut() -> u64) {
            const TOP: u64 = (1 << 51) + (1 << 16) - 1;
            for round in 0..2000 {
                let mut make = || -> [[u64; 5]; 8] { std::array::from_fn(|_| std::array::from_fn(|_| match (round, next() % 8) { (0, _) => TOP, (_, 0) => TOP, (_, 1) => 0, (_, 2) => MASK, _ => next() % (TOP + 1) })) };
                let (a, b) = (make(), make());
                let (x, y) = (Fe::load(a), Fe::load(b));
                let (product, square, sum, difference) = (x.mul(&y), x.square(), x.add(&y), x.sub(&y));
                for found in [product, square, sum, difference] {
                    assert!(found.0.map(numbers).iter().flatten().all(|&limb| limb <= TOP));
                }
                let (p, q) = (product.bytes(), square.bytes());
                for n in 0..8 {
                    let (a, b) = (whole(&a[n]), whole(&b[n]));
                    assert_eq!((p[n], q[n]), (times(&a, &b), times(&a, &a)));
                }
                // (a + b)(a - b) = a^2 - b^2, and a + b - b = a
                let left = sum.mul(&difference).bytes();
                assert_eq!(left, x.square().sub(&y.square()).bytes());
                assert_eq!(sum.sub(&y).bytes(), x.bytes());
                assert_eq!(x.mul(&x.invert()).bytes().map(|b| b == one()), x.bytes().map(|b| b != [0; 32]));
            }
            // p, p + 1 and 2^255 - 1 have a shorter form.
            let near = |low| Fe::load([[low, MASK, MASK, MASK, MASK]; 8]).bytes()[0];
            assert_eq!((near(MASK - 18), near(MASK - 17), near(MASK)[0]), ([0; 32], one(), 18));
            assert_eq!(near(MASK - 19)[0], 236);
        }
        fn one() -> Key {
            std::array::from_fn(|n| (n == 0) as u8)
        }
        /// Any limbs as a number less than 2^256, still modulo p.
        fn whole(limbs: &[u64; 5]) -> Key {
            let mut total = [0u8; 33];
            for (n, limb) in limbs.iter().enumerate() {
                let (mut up, wide) = (0u16, (*limb as u128) << (51 * n % 8));
                for (at, byte) in total.iter_mut().enumerate().skip(51 * n / 8) {
                    let sum = *byte as u16 + up + (wide.checked_shr(8 * (at - 51 * n / 8) as u32).unwrap_or(0) & 255) as u16;
                    (*byte, up) = (sum as u8, sum >> 8);
                }
            }
            assert_eq!(total[32], 0);
            total[..32].try_into().unwrap()
        }
        /// The product modulo p, byte by byte.
        fn times(a: &Key, b: &Key) -> Key {
            let mut r = [0u64; 64];
            for i in 0..32 {
                for j in 0..32 {
                    r[i + j] += a[i] as u64 * b[j] as u64;
                }
            }
            for _ in 0..4 {
                for n in (32..64).rev() {
                    r[n - 32] += 38 * std::mem::take(&mut r[n]);
                }
                for n in 0..63 {
                    r[n + 1] += r[n] >> 8;
                    r[n] &= 255;
                }
            }
            r[0] += 19 * (r[31] >> 7);
            r[31] &= 127;
            for _ in 0..2 {
                for n in 0..31 {
                    r[n + 1] += r[n] >> 8;
                    r[n] &= 255;
                }
            }
            if r[31] == 127 && r[1..31].iter().all(|&b| b == 255) && r[0] >= 237 {
                r[0] -= 237;
                r[1..32].fill(0);
            }
            std::array::from_fn(|n| r[n] as u8)
        }
    }
}

#[cfg(all(test, target_arch = "x86_64"))]
mod tests {
    use super::*;
    use curve25519_dalek::constants::ED25519_BASEPOINT_POINT;
    use sha2::{Digest, Sha512};

    /// Numbers that are the same in every run.
    struct Numbers(u64);
    impl Numbers {
        fn next(&mut self) -> u64 {
            self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
            let x = (self.0 ^ self.0 >> 30).wrapping_mul(0xbf58_476d_1ce4_e5b9);
            let x = (x ^ x >> 27).wrapping_mul(0x94d0_49bb_1331_11eb);
            x ^ x >> 31
        }
        fn below(&mut self, n: usize) -> usize {
            (self.next() % n as u64) as usize
        }
        fn scalar(&mut self) -> Scalar {
            Scalar::from_bytes_mod_order(std::array::from_fn(|_| self.next() as u8))
        }
    }

    #[test]
    fn digits_make_the_number_again() {
        let mut r = Numbers(1);
        for _ in 0..2000 {
            let value = match r.below(4) { 0 => Scalar::ZERO, 1 => -Scalar::ONE, _ => r.scalar() };
            let (small, large) = (digits::<4, 64>(value.as_bytes()), digits::<8, 32>(value.as_bytes()));
            assert!(small.iter().all(|d| d.abs() <= 8) && large.iter().all(|d| d.abs() <= 128));
            let sum = |digits: &[i16], base: u64| digits.iter().rev().fold(Scalar::ZERO, |sum, &d| {
                let one = Scalar::from(d.unsigned_abs());
                sum * Scalar::from(base) + if d < 0 { -one } else { one }
            });
            assert_eq!((sum(&small, 16), sum(&large, 256)), (value, value));
        }
    }

    #[test]
    fn the_field_is_right() {
        if can() {
            let mut r = Numbers(2);
            // SAFETY: `can` found the instructions.
            unsafe { lanes::tests::field(&mut || r.next()) };
        }
    }

    #[test]
    fn hashes_are_those_of_the_library() {
        if can() {
            let mut r = Numbers(4);
            for _ in 0..500 {
                let all: [[Vec<u8>; 3]; 8] = std::array::from_fn(|_| std::array::from_fn(|_| (0..r.below(200)).map(|_| r.next() as u8).collect()));
                // SAFETY: `can` found the instructions.
                let found = unsafe { lanes::sha512(&std::array::from_fn(|n| std::array::from_fn(|part| &all[n][part][..]))) };
                for (found, parts) in found.iter().zip(&all) {
                    assert_eq!(found[..], Sha512::digest(parts.concat())[..]);
                }
            }
        }
    }

    /// Good signatures, broken ones, and ones made by somebody who knows the points of small order. The lanes alone have to give the answer
    /// of `verify_strict` for each of them, wherever it stands among the eight.
    #[test]
    fn every_answer_is_the_one_of_verify_strict() {
        if !can() {
            return;
        }
        const ORDER: [u8; 32] = [0xed, 0xd3, 0xf5, 0x5c, 0x1a, 0x63, 0x12, 0x58, 0xd6, 0x9c, 0xf7, 0xa2, 0xde, 0xf9, 0xde, 0x14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10];
        let (mut r, mut tried) = (Numbers(3), vec![]);
        for n in 0..40_000 {
            let kind = n % 10;
            let message: Vec<u8> = (0..r.below(300)).map(|_| r.next() as u8).collect();
            let secret = if kind == 8 { Scalar::ZERO } else { r.scalar() };
            let nonce = if kind == 9 { Scalar::ZERO } else { r.scalar() };
            let mut torsion = |on: bool| EIGHT_TORSION[if on { r.below(8) } else { 0 }];
            let (public, point) = (ED25519_BASEPOINT_POINT * secret + torsion(kind >= 6 && kind != 9), ED25519_BASEPOINT_POINT * nonce + torsion(kind >= 7));
            let (a, mut start) = (public.compress().0, point.compress().0);
            if kind == 1 {
                start[31] ^= 0x80;                                                              // the point on the other side, with a fitting s
            }
            if kind == 9 && n % 20 == 9 {
                start = [&[0xee][..], &[0xff; 30], &[0x7f]].concat().try_into().unwrap();       // the neutral point, written as p + 1
            }
            let k = Scalar::from_bytes_mod_order_wide(&Sha512::new().chain_update(start).chain_update(a).chain_update(&message).finalize().into());
            let mut signature: [u8; 64] = [start, (nonce + k * secret).to_bytes()].concat().try_into().unwrap();
            let mut message = message;
            match kind {
                2 => signature[r.below(64)] ^= 1 << r.below(8),
                3 if !message.is_empty() => {
                    let at = r.below(message.len());
                    message[at] ^= 1 << r.below(8);
                }
                4 => {
                    let mut up = 0;                                                             // the same s, plus the order of the group
                    for (byte, more) in signature[32..].iter_mut().zip(ORDER) {
                        let sum = *byte as u16 + more as u16 + up;
                        (*byte, up) = (sum as u8, sum >> 8);
                    }
                }
                5 => signature = std::array::from_fn(|_| r.next() as u8),
                _ => (),
            }
            tried.push((a, message, signature, kind));
        }
        let mut good = [[0; 2]; 10];
        let mut kept = vec![];
        for some in tried.chunks(8) {
            kept.extend(tables(&std::array::from_fn(|n| some[n].0)));
        }
        let jobs: Vec<Job> = tried.iter().zip(&kept).map(|(t, table)| Job { key: VerifyingKey::from_bytes(&t.0).unwrap(), table: table.as_ref(), message: &t.1, signature: &t.2 }).collect();
        for ((job, found), t) in jobs.iter().zip(answers(&jobs)).zip(&tried) {
            let want = job.key.verify_strict(&t.1, &Signature::from_bytes(&t.2)).is_ok();
            assert_eq!(found, want, "kind {}", t.3);
            good[t.3][want as usize] += 1;
        }
        println!("refused and accepted of each kind: {good:?}");
        assert!(good[0][1] == 4000 && good[1][1] + good[2][1] + good[4][1] + good[5][1] + good[8][1] + good[9][1] == 0);
        assert!(good[6..8].iter().all(|g| g[0] > 100 && g[1] > 100));
    }

    /// Keys whose encoding is not the usual one never reach the lanes, but still get the answer of the library.
    #[test]
    fn unusual_keys_are_left_to_the_library() {
        if !can() {
            return;
        }
        let mut seen = 0;
        for low in 0xed..=0xffu8 {
            for top in [0x7f, 0xff] {
                let raw: Key = [&[low][..], &[0xff; 30], &[top]].concat().try_into().unwrap();
                assert!(tables(&[raw; 8])[3].is_none());
                seen += VerifyingKey::from_bytes(&raw).is_ok() as u32;
            }
        }
        assert!(seen > 0);
        for n in 0..=255u8 {
            let raw = [n; 32];
            if VerifyingKey::from_bytes(&raw).is_err() {
                assert!(tables(&[raw; 8])[0].is_none());
            }
        }
    }
}
