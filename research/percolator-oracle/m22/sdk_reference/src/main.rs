//! Decodes price accounts with Pyth's published SDK. Reads `<account data in hex> <unix time>` lines and prints one JSON object for each.
use anchor_lang::{prelude::Clock, AccountDeserialize};
use pyth_solana_receiver_sdk::price_update::{get_feed_id_from_hex, PriceUpdateV2, VerificationLevel};
use std::io::{stdin, BufRead};

const FEED: &str = "ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d";

fn main() {
    let feed = get_feed_id_from_hex(FEED).unwrap();
    for line in stdin().lock().lines() {
        let line = line.unwrap();
        let (data, now) = line.split_once(' ').unwrap();
        let data = hex::decode(data).unwrap();
        let clock = Clock { unix_timestamp: now.parse().unwrap(), ..Clock::default() };
        let answer = match PriceUpdateV2::try_deserialize(&mut &data[..]) {
            Err(_) => serde_json::json!({ "decoded": null }),
            Ok(update) => {
                let m = update.price_message;
                serde_json::json!({
                    "decoded": {
                        "write_authority": hex::encode(update.write_authority.to_bytes()), "full": update.verification_level == VerificationLevel::Full,
                        "feed_id": hex::encode(m.feed_id), "price": m.price, "conf": m.conf, "exponent": m.exponent, "publish_time": m.publish_time,
                        "prev_publish_time": m.prev_publish_time, "ema_price": m.ema_price, "ema_conf": m.ema_conf, "posted_slot": update.posted_slot,
                    },
                    "usable_within_30_seconds": update.get_price_no_older_than(&clock, 30, &feed).is_ok(),
                })
            }
        };
        println!("{answer}");
    }
}
