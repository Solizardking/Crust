//! The old and the new oracle adapter of percolator-lean, before and after #464, on the same Core and the same feeds.
//! `ab.py` puts this file beside upstream's own tests, whose world of accounts it uses, and reads the rows it prints.
use super::*;
use crate::unfunded_companion_tests::oracle_accounts;
use crate::world::*;

const NOW: i64 = 1_760_000_000;
const LIMIT: i64 = 30;

/// What differs between the two.
#[derive(Clone, Copy, PartialEq, Debug)]
enum Abi {
    Old,
    New,
}
use Abi::*;

impl Abi {
    fn elf(self) -> Vec<u8> {
        elf(if self == Old { "old/oracle_adapter.so" } else { "oracle_adapter.so" })
    }
    fn record(self) -> usize {
        if self == Old { 464 } else { 456 }
    }
    /// Where the state of the base side begins. All fields before 304 are where they were.
    fn base(self) -> usize {
        if self == Old { 312 } else { 304 }
    }
}

const AVERAGE: usize = 288;

#[derive(Clone, Copy)]
struct Setup {
    limit: u64,
    alpha: u64,
    deviation: u64,
    /// Only the old one has it.
    hybrid: bool,
    quote: bool,
}

const PLAIN: Setup = Setup { limit: LIMIT as u64, alpha: 0, deviation: 0, hybrid: false, quote: false };

fn init_data(abi: Abi, s: Setup) -> Vec<u8> {
    let mut data = vec![0, s.quote as u8, 1, s.quote as u8];
    data.extend(s.limit.to_le_bytes());
    data.extend(100u64.to_le_bytes());
    data.extend([0x28; 32]);
    data.extend([if s.quote { 0x28 } else { 0 }; 32]);
    if abi == Old {
        data.push(s.hybrid as u8);
    }
    data.extend(s.alpha.to_le_bytes());
    data.extend(s.deviation.to_le_bytes());
    data
}

struct Bed {
    w: World,
    abi: Abi,
    program: Address,
    adapter: Address,
    key: Keypair,
    accounts: Vec<AccountMeta>,
    slots: u64,
}

impl Bed {
    /// A market and its feed, and an account for the adapter that is still empty.
    fn empty(abi: Abi, size: usize, quote: bool) -> (Bed, Keypair) {
        let mut w = World::new();
        let program = Address::new_unique();
        w.svm.add_program(program, &abi.elf()).unwrap();
        let adapter = Keypair::new();
        let mut accounts = oracle_accounts(&mut w, program, b"orac", adapter.pubkey());
        if quote {
            accounts.push(AccountMeta::new_readonly(crate::unfunded_companion_tests::pyth_feed(&mut w), false));
        }
        create_prog_acc_at(&mut w.svm, adapter.pubkey(), &program, size);
        (Bed { w, abi, program, adapter: adapter.pubkey(), key: adapter.insecure_clone(), accounts, slots: 10 }, adapter)
    }

    fn new(abi: Abi, s: Setup) -> Bed {
        let (mut b, adapter) = Bed::empty(abi, abi.record(), s.quote);
        let units = b.send(vec![b.ix(b.accounts.clone(), init_data(abi, s))], &[&adapter]).unwrap();
        row(abi, "units", "init", &Ok(units));
        b
    }

    fn ix(&self, accounts: Vec<AccountMeta>, data: Vec<u8>) -> Instruction {
        Instruction { program_id: self.program, accounts, data }
    }
    fn send(&mut self, ixs: Vec<Instruction>, signers: &[&Keypair]) -> Result<u64, String> {
        self.w.send_all(&ixs, signers).map(|s| s.0)
    }
    fn feed(&self, side: usize) -> Address {
        self.accounts[4 + side].pubkey
    }
    fn market(&self) -> Address {
        self.accounts[3].pubkey
    }
    fn look(&self, side: usize) -> Instruction {
        let accounts = vec![AccountMeta::new(self.adapter, false), AccountMeta::new_readonly(self.feed(side), false)];
        // 1 is a Pyth feed on the base side, 5 one on the quote side
        self.ix(accounts, vec![2, 1 + 4 * side as u8])
    }
    fn crank(&self) -> Instruction {
        self.ix(vec![
            AccountMeta::new_readonly(self.adapter, false), AccountMeta::new(self.market(), false),
            AccountMeta::new_readonly(self.accounts[1].pubkey, false), AccountMeta::new_readonly(self.accounts[2].pubkey, false),
        ], vec![1])
    }

    /// `price` in millionths, published at `NOW + at`.
    fn publish(&mut self, side: usize, price: u64, at: i64) {
        let key = self.feed(side);
        let mut account = self.w.svm.get_account(&key).unwrap();
        account.data[73..81].copy_from_slice(&price.to_le_bytes());
        account.data[93..101].copy_from_slice(&(NOW + at).to_le_bytes());
        self.w.svm.set_account(key, account).unwrap();
    }
    /// Some slots later the clock says `NOW + at`.
    fn clock(&mut self, at: i64) {
        self.w.wait(self.slots);
        let mut clock: Clock = self.w.svm.get_sysvar();
        clock.unix_timestamp = NOW + at;
        self.w.svm.set_sysvar(&clock);
    }
    /// A look and a crank in one transaction.
    fn tick(&mut self) -> Result<u64, String> {
        self.send(vec![self.look(0), self.crank()], &[])
    }
    fn word(&self, at: usize) -> u64 {
        u64::from_le_bytes(self.w.data(self.adapter)[at..at + 8].try_into().unwrap())
    }
    fn side(&self, field: usize) -> u64 {
        self.word(self.abi.base() + 8 * field)
    }
    fn heard(&self) -> (u64, u64) {
        (self.w.of_market(self.market(), "markPrice"), self.w.of_market(self.market(), "lastOracleSlot"))
    }
}

const ID: usize = 2;
const TIME: usize = 5;

/// One line for `ab.py`.
fn row(abi: Abi, group: &str, case: &str, result: &Result<u64, String>) {
    let (what, units) = match result {
        Ok(units) => ("ok".to_string(), *units),
        Err(e) => (e.replace('"', "'"), 0),
    };
    println!("ROW {{\"abi\": \"{abi:?}\", \"group\": \"{group}\", \"case\": \"{case}\", \"result\": \"{what}\", \"units\": {units}}}");
}

fn refused(result: Result<u64, String>, code: &str) -> Result<u64, String> {
    let error = result.clone().expect_err("this must not work");
    assert!(error.contains(code), "{error}, not {code}");
    result
}

const STALE: &str = "Custom(300)";
const SHAPE: &str = "InvalidAccountData";

#[test]
fn only_its_own_lengths_are_taken() {
    for abi in [Old, New] {
        let own = init_data(abi, PLAIN);
        for bytes in 98..=103 {
            for size in [455, 456, 457, 463, 464, 465] {
                let (mut b, adapter) = Bed::empty(abi, size, false);
                let mut data = own.clone();
                data.resize(bytes, 0);
                let result = b.send(vec![b.ix(b.accounts.clone(), data)], &[&adapter]);
                assert_eq!(result.is_ok(), bytes == own.len() && size == abi.record(), "{abi:?} {bytes} {size} {result:?}");
                row(abi, "length", &format!("{bytes} bytes of data, {size} of account"), &result);
            }
        }
    }
}

/// The program is replaced and the account stays.
#[test]
fn a_record_of_the_other_one_is_refused() {
    for (from, to) in [(Old, New), (New, Old)] {
        let mut b = Bed::new(from, PLAIN);
        b.clock(0);
        b.tick().unwrap();
        b.w.svm.add_program(b.program, &to.elf()).unwrap();
        let before = b.w.data(b.adapter);
        b.clock(1);
        for (name, ix) in [("look", b.look(0)), ("crank", b.crank())] {
            let result = refused(b.send(vec![ix], &[]), SHAPE);
            row(to, "record of the other one", name, &result);
        }
        assert_eq!(b.w.data(b.adapter), before);
        // and nobody can write over it either, for a new record needs an empty account
        let key = b.key.insecure_clone();
        let result = b.send(vec![b.ix(b.accounts.clone(), init_data(to, PLAIN))], &[&key]);
        assert!(result.is_err());
        row(to, "record of the other one", "init again", &result);
    }
}

/// The length is no version. Cut to 456 bytes, an old record passes for a new one, and its last 152 bytes are read
/// 8 bytes too early. A look writes into it. The crank then finds another DEX in it than the market's, and stops.
#[test]
fn a_cut_record_is_read_wrong_and_gives_no_price() {
    let mut b = Bed::new(Old, Setup { alpha: 5_000, ..PLAIN });
    b.clock(0);
    b.tick().unwrap();
    let old = b.w.data(b.adapter);
    let mut account = b.w.svm.get_account(&b.adapter).unwrap();
    account.data.truncate(456);
    b.w.svm.set_account(b.adapter, account).unwrap();
    b.w.svm.add_program(b.program, &New.elf()).unwrap();
    b.abi = New;
    let word = |at: usize| u64::from_le_bytes(old[at..at + 8].try_into().unwrap());
    let (moved_at, seen, dex_end) = (word(304), word(312), word(448));
    assert_ne!(moved_at, seen);
    assert_eq!((b.side(0), b.side(1), b.word(448)), (moved_at, seen, dex_end));
    b.clock(1);
    b.publish(0, PRICE + 1, 1);
    let before = b.heard();
    let result = b.send(vec![b.look(0)], &[]);
    assert!(result.is_ok(), "{result:?}");
    row(New, "record of the other one", "cut to 456 bytes: look", &result);
    let result = refused(b.send(vec![b.crank()], &[]), "Custom(110)");
    row(New, "record of the other one", "cut to 456 bytes: crank", &result);
    assert_eq!(b.heard(), before);
}

#[test]
fn how_long_a_silent_feed_is_heard() {
    let smooth = Setup { alpha: 5_000, ..PLAIN };
    for (abi, name, s) in [
        (Old, "plain", PLAIN), (New, "plain", PLAIN), (Old, "smoothed", smooth), (New, "smoothed", smooth),
        (Old, "after hours", Setup { hybrid: true, ..smooth }),
    ] {
        let mut b = Bed::new(abi, s);
        b.clock(0);
        b.tick().unwrap();
        let first = b.heard();
        for age in [LIMIT, LIMIT + 1, 2 * LIMIT, 100 * LIMIT, 1_000 * LIMIT] {
            let before = b.heard();
            b.clock(age);
            // the after-hours average counts for 50 slots, whatever the clock says, and ten pass each time
            let result = if age <= LIMIT || s.hybrid { b.tick() } else { refused(b.tick(), STALE) };
            assert!(result.is_ok() == (b.heard().1 > before.1), "a refused crank changes nothing");
            assert_eq!(b.heard().0, first.0);
            row(abi, name, &format!("last price {age} s old"), &result);
        }
        let last = refused({ b.clock(1_001 * LIMIT); b.tick() }, STALE);
        row(abi, name, "60 slots after the last price", &last);
    }
}

/// Looking again, also at the same or an older publication, never makes a price younger.
#[test]
fn looking_again_makes_nothing_young() {
    for abi in [Old, New] {
        let mut b = Bed::new(abi, Setup { alpha: 5_000, deviation: 100, ..PLAIN });
        b.clock(0);
        b.publish(0, PRICE, 0);
        b.tick().unwrap();
        b.publish(0, 2 * PRICE, 5);
        b.clock(5);
        b.tick().unwrap();
        let state = (b.word(AVERAGE), b.side(ID), b.side(TIME));
        for at in 6..=5 + LIMIT {
            if at % 2 == 0 {
                b.publish(0, PRICE, 1); // an older one is put back
            } else {
                b.publish(0, 2 * PRICE, 5);
            }
            b.clock(at);
            b.slots = 1;
            b.tick().unwrap();
            assert_eq!((b.word(AVERAGE), b.side(ID), b.side(TIME)), state);
        }
        b.clock(6 + LIMIT);
        let result = refused(b.tick(), STALE);
        row(abi, "looked at again", "30 looks in 30 s, then one more second", &result);
    }
}

/// Upstream takes a Pyth price that is dated up to 30 s ahead, so it is heard for up to 30 s longer.
#[test]
fn a_price_from_the_future() {
    for abi in [Old, New] {
        for ahead in [1, 30, 31, 3_600] {
            let mut b = Bed::new(abi, PLAIN);
            b.clock(0);
            b.publish(0, PRICE, ahead);
            let result = if ahead <= 30 { b.tick() } else { refused(b.tick(), STALE) };
            row(abi, "from the future", &format!("dated {ahead} s ahead"), &result);
            if ahead == 30 {
                b.clock(ahead + LIMIT);
                let result = b.tick();
                assert!(result.is_ok());
                row(abi, "from the future", "dated 30 s ahead, 60 s later", &result);
                b.clock(ahead + LIMIT + 1);
                row(abi, "from the future", "dated 30 s ahead, 61 s later", &refused(b.tick(), STALE));
            }
        }
    }
}

#[test]
fn another_account_in_each_place() {
    for abi in [Old, New] {
        let mut b = Bed::new(abi, PLAIN);
        b.clock(0);
        b.tick().unwrap();
        let mut stranger = Bed::new(abi, PLAIN);
        let other = Address::new_unique();
        let feed = b.feed(0);
        let real = b.w.svm.get_account(&feed).unwrap();
        b.clock(1);

        b.w.svm.set_account(other, real.clone()).unwrap();
        let mut look = b.look(0);
        look.accounts[1].pubkey = other;
        row(abi, "another account", "feed with the same bytes at another address", &refused(b.send(vec![look], &[]), "Custom(302)"));

        let mut moved = real.clone();
        moved.owner = other;
        b.w.svm.set_account(feed, moved).unwrap();
        row(abi, "another account", "feed of another program", &refused(b.send(vec![b.look(0)], &[]), "IllegalOwner"));

        for (name, at, value) in [("another feed id", 41, 0x29u8), ("not fully verified", 40, 0), ("another kind of account", 0, 0)] {
            let mut wrong = real.clone();
            wrong.data[at] = value;
            b.w.svm.set_account(feed, wrong).unwrap();
            row(abi, "another account", name, &refused(b.tick(), STALE));
        }
        b.w.svm.set_account(feed, real).unwrap();

        // The accounts of another market that has its own adapter
        for (name, place) in [("market of another adapter", 1), ("signer of another adapter", 2)] {
            let from = [stranger.adapter, stranger.market(), stranger.accounts[1].pubkey][place];
            let account = stranger.w.svm.get_account(&from).unwrap_or_default();
            let mut account = account;
            if place == 1 {
                account.owner = b.accounts[2].pubkey;
            }
            b.w.svm.set_account(from, account).unwrap();
            let mut crank = b.crank();
            crank.accounts[place].pubkey = from;
            let result = b.send(vec![b.look(0), crank], &[]);
            assert!(result.is_err(), "{name}");
            row(abi, "another account", name, &result);
        }
        let mut account = b.w.svm.get_account(&b.adapter).unwrap();
        account.owner = other;
        b.w.svm.set_account(b.adapter, account).unwrap();
        let result = b.tick();
        assert!(result.is_err());
        row(abi, "another account", "adapter of another program", &result);

        // Init: the market has to name this adapter's signer
        let (mut fresh, key) = Bed::empty(abi, abi.record(), false);
        let mut accounts = fresh.accounts.clone();
        accounts[1].pubkey = other;
        let result = fresh.send(vec![fresh.ix(accounts, init_data(abi, PLAIN))], &[&key]);
        assert!(result.is_err());
        row(abi, "another account", "init with another signer", &result);
        stranger.clock(1);
        assert!(stranger.tick().is_ok());
    }
}

#[test]
fn a_price_in_another_currency() {
    const MOST: u64 = 1_000_000_000_000;
    for abi in [Old, New] {
        for (name, base, quote, age, code) in [
            ("300 over 150", 300 * U, 150 * U, 0, ""),
            ("a ratio that rounds to 0", 1, MOST, 0, "Custom("),
            ("a ratio above the largest price", MOST, 1, 0, "Custom("),
            ("only the quote is too old", 300 * U, 150 * U, LIMIT + 1, STALE),
        ] {
            let mut b = Bed::new(abi, Setup { quote: true, ..PLAIN });
            b.clock(0);
            b.publish(0, base, 0);
            b.publish(1, quote, -age);
            let all = vec![b.look(0), b.look(1), b.crank()];
            let result = b.send(all, &[]);
            let result = if code.is_empty() { Ok(result.unwrap()) } else { refused(result, code) };
            if code.is_empty() {
                assert_eq!(b.heard().0, 2 * U);
            }
            row(abi, "price in another currency", name, &result);
        }
    }
}

/// The average, worked out again from the text of the rule and in wider numbers.
fn average(before: u64, price: u64, alpha: u64, deviation: u64) -> u64 {
    if before == 0 {
        return price;
    }
    let up = |a: u128, b: u128| (a * b).div_ceil(10_000);
    let (old, new) = (before as i128, price as i128);
    let most = up(before as u128, deviation as u128) as i128;
    let gap = if deviation == 0 { new - old } else { (new - old).clamp(-most, most) };
    let step = up(gap.unsigned_abs(), alpha as u128) as i128;
    (old + if alpha == 0 { gap } else { step * gap.signum() }) as u64
}

#[test]
fn the_average_is_the_same_in_both() {
    for (alpha, deviation) in [(5_000, 100), (1, 0), (9_999, 10_000), (10_000, 1), (300, 5_000)] {
        let mut found = vec![];
        for abi in [Old, New] {
            let mut b = Bed::new(abi, Setup { alpha, deviation, ..PLAIN });
            let (mut seed, mut want, mut all, mut last) = (alpha * 31 + deviation, 0, vec![], Ok(0));
            b.slots = 1;
            for at in 1..=100 {
                seed = seed.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
                let price = 1 + (seed >> 20) % if at % 7 == 0 { 1_000_000_000_000 } else { 200 * U };
                b.publish(0, price, at);
                b.clock(at);
                last = b.send(vec![b.look(0)], &[]);
                want = average(want, price, alpha, deviation);
                assert_eq!(b.word(AVERAGE), want, "{abi:?} after {at} prices");
                all.push(want);
            }
            row(abi, "average", &format!("100 prices, share {alpha}, step {deviation}"), &last);
            found.push(all);
        }
        assert_eq!(found[0], found[1]);
    }
}

/// Upstream lets a market choose up to 9,000 s. The 30 s of this project are a choice at init, and have to be checked there.
#[test]
fn which_age_limits_init_takes() {
    for abi in [Old, New] {
        for limit in [0, 1, 30, 31, 9_000, 9_001] {
            let (mut b, adapter) = Bed::empty(abi, abi.record(), false);
            let result = b.send(vec![b.ix(b.accounts.clone(), init_data(abi, Setup { limit, ..PLAIN }))], &[&adapter]);
            assert_eq!(result.is_ok(), (1..=9_000).contains(&limit));
            row(abi, "age limit at init", &format!("{limit} s"), &result);
        }
    }
}

/// The market has a limit of its own, in slots. A price that is sent at the end of the feed's limit is traded on until the end of the market's.
#[test]
fn the_two_limits_add_up() {
    for abi in [Old, New] {
        let mut b = Bed::new(abi, PLAIN);
        b.clock(LIMIT);
        b.tick().unwrap();
        let market = b.market();
        b.w.markets.push(market);
        let (one, two) = (b.w.owner(10_000 * U), b.w.owner(10_000 * U));
        b.w.wait(MAX_STALENESS);
        let last = b.w.trade(market, &one, &two, U).map(|sent| sent.0);
        assert!(last.is_ok(), "{last:?}");
        row(abi, "two limits", "trade at the end of both", &last);
        b.w.wait(1);
        for (name, long, short, works) in [("larger positions one slot later", &one, &two, false), ("closing one slot later", &two, &one, true)] {
            let late = b.w.trade(market, long, short, U).map(|sent| sent.0);
            assert_eq!(late.is_ok(), works, "{abi:?} {name} {late:?}");
            row(abi, "two limits", name, &late);
        }
    }
}
