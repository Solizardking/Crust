//! Line protocol for replay.py; the only arithmetic here is from bitcoin-units.
use bitcoin_units::{amount::Denomination, Amount};
use std::io::{self, BufRead};

fn amount(s: &str) -> Option<Amount> {
    Amount::from_sat(s.parse().expect("u64 fixture")).ok()
}

fn sats(value: Option<Amount>) -> String {
    value.map_or_else(|| "-".into(), |x| x.to_sat().to_string())
}

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.expect("fixture");
        let fields: Vec<_> = line.split_ascii_whitespace().collect();
        match fields.as_slice() {
            ["sat", x] => println!("{}", sats(amount(x))),
            ["pair", a, b] => match (amount(a), amount(b)) {
                (Some(x), Some(y)) => {
                    println!("{} {}", sats(x.checked_add(y)), sats(x.checked_sub(y)));
                }
                _ => println!("- -"), // at least one operand failed construction
            },
            ["unit", symbol, decimal, raw] => {
                let unit = match *symbol {
                    "sat" => Denomination::Satoshi,
                    "bit" => Denomination::Bit,
                    "mBTC" => Denomination::MilliBitcoin,
                    "cBTC" => Denomination::CentiBitcoin,
                    "BTC" => Denomination::Bitcoin,
                    _ => panic!("bad unit fixture"),
                };
                let parsed = Amount::from_str_in(decimal, unit).ok();
                // Independent reverse input: do not feed the parsed value back.
                let display = amount(raw).map_or_else(|| "-".into(), |v| v.to_string_in(unit));
                println!("{} {}", sats(parsed), display);
            }
            _ => panic!("bad fixture"),
        }
    }
}
