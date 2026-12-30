// ABI and state reader from the pinned Percolator v16 wrapper.
use percolator_prog::{
    ix::{CrankObservationHint, Instruction},
    state::{portfolio_account_len_for_market_slots, read_asset_oracle_profile},
};
use serde_json::json;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn main() {
    let mut args = std::env::args().skip(1);
    match args.next().as_deref() {
        Some("abi") => {
            let crank = Instruction::PermissionlessCrank {
                now_slot: 2,
                observations: vec![CrankObservationHint { asset_index: 0, oracle_accounts: 1 }],
            };
            println!("{}", json!({
                "init_portfolio": hex(&Instruction::InitPortfolio.encode()),
                "portfolio_bytes": portfolio_account_len_for_market_slots(1).unwrap(),
                "crank": hex(&crank.encode()),
            }));
        }
        Some("profile") => {
            let bytes = std::fs::read(args.next().expect("market data path")).unwrap();
            let profile = read_asset_oracle_profile(&bytes, 0).unwrap();
            println!("{}", json!({
                "mode": profile.oracle_mode,
                "leg_count": profile.oracle_leg_count,
                "feed_id": hex(&profile.oracle_leg_feeds[0]),
                "price_e6": profile.oracle_leg_prices_e6[0],
                "target_e6": profile.oracle_target_price_e6,
                "publish_time": profile.oracle_leg_publish_times[0],
                "target_publish_time": profile.oracle_target_publish_time,
                "last_good_slot": profile.last_good_oracle_slot,
            }));
        }
        _ => panic!("expected abi or profile <market.bin>"),
    }
}
