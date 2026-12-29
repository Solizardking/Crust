// Standalone host probe against the pinned wrapper library. Accounts are synthetic.
use percolator_prog::{
    error::PercolatorError,
    ix::Instruction,
    state::{market_account_len_for_capacity, read_asset_oracle_profile},
    oracle_v16::{read_oracle_leg_price_from_bytes, PYTH_RECEIVER_PROGRAM_ID},
};
use serde_json::Value;
use solana_program::{program_error::ProgramError, pubkey, pubkey::Pubkey};

const FEED: [u8; 32] = [
    0xef, 0x0d, 0x8b, 0x6f, 0xda, 0x2c, 0xeb, 0xa4, 0x1d, 0xa1, 0x5d, 0x40, 0x95,
    0xd1, 0xda, 0x39, 0x2a, 0x0d, 0x2f, 0x8e, 0xd0, 0xc6, 0xc7, 0xbc, 0x0f, 0x4c,
    0xfa, 0xc8, 0xc2, 0x80, 0xb5, 0x6d,
];
const ACCOUNT: Pubkey = pubkey!("7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE");
const CORE: Pubkey = pubkey!("rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ");
const PRO_COMPATIBLE: Pubkey = pubkey!("rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp");
const LAZER: Pubkey = pubkey!("pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt");
const PRICE: i64 = 12_345_699_999;
const NOW: i64 = 1_771_339_368;

fn fixture(publish: i64, conf: u64) -> [u8; 134] {
    let mut data = [0; 134];
    data[..8].copy_from_slice(&[0x22, 0xf1, 0x23, 0x63, 0x9d, 0x7e, 0xf4, 0xcd]);
    data[40] = 1;
    data[41..73].copy_from_slice(&FEED);
    data[73..81].copy_from_slice(&PRICE.to_le_bytes());
    data[81..89].copy_from_slice(&conf.to_le_bytes());
    data[89..93].copy_from_slice(&(-8i32).to_le_bytes());
    data[93..101].copy_from_slice(&publish.to_le_bytes());
    data
}

fn check_rpc_snapshot() {
    let snapshot: Value = serde_json::from_str(include_str!("sol_receiver_snapshot.json")).unwrap();
    let owner: Pubkey = snapshot["owner"].as_str().unwrap().parse().unwrap();
    let address: Pubkey = snapshot["address"].as_str().unwrap().parse().unwrap();
    let now = snapshot["block_time"].as_i64().unwrap();
    let hex = snapshot["data_hex"].as_str().unwrap();
    let data: Vec<_> = (0..hex.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
        .collect();
    assert_eq!((address, owner), (ACCOUNT, CORE));
    assert_eq!(snapshot["executable"].as_bool(), Some(false));
    let leg = read_oracle_leg_price_from_bytes(&owner, &address, &data, &FEED, now, 30, 50)
        .expect("finalized account snapshot qualifies at its recorded block time");
    assert_eq!((leg.price_e6, leg.price_e12, now - leg.publish_time),
               (59_615_628, 59_615_628_410_000, 5));
    assert_eq!(
        read_oracle_leg_price_from_bytes(&owner, &address, &data, &FEED, now + 26, 30, 50),
        Err(PercolatorError::OracleStale.into())
    );
    println!("captured SOL/USD receiver snapshot: accepted at capture slot {}, stale after 26s",
             snapshot["context"]["slot"]);
}

fn encode_fixture() {
    let init = Instruction::InitMarket {
        max_portfolio_assets: 1,
        h_min: 0,
        h_max: 10,
        initial_price: 60_000_000,
        min_nonzero_mm_req: 1,
        min_nonzero_im_req: 2,
        maintenance_margin_bps: 10_000,
        initial_margin_bps: 10_000,
        max_trading_fee_bps: 10_000,
        trade_fee_base_bps: 0,
        liquidation_fee_bps: 0,
        liquidation_fee_cap: 0,
        min_liquidation_abs: 0,
        max_price_move_bps_per_slot: 1_000,
        max_accrual_dt_slots: 4,
        max_abs_funding_e9_per_slot: 0,
        min_funding_lifetime_slots: 4,
        max_account_b_settlement_chunks: 1,
        max_bankrupt_close_chunks: 1,
        max_bankrupt_close_lifetime_slots: 100,
        maintenance_fee_per_slot: 0,
    };
    let configure = Instruction::ConfigureHybridOracle {
        asset_index: 0,
        market_id: 1,
        now_slot: 1,
        now_unix_ts: 1_798_559_638,
        oracle_leg_count: 1,
        oracle_leg_flags: 0,
        max_staleness_secs: 30,
        hybrid_soft_stale_slots: 60,
        mark_ewma_halflife_slots: 1,
        mark_min_fee: 0,
        invert: 0,
        unit_scale: 0,
        conf_filter_bps: 50,
        oracle_leg_feeds: [FEED, [0; 32], [0; 32]],
        observation_sequence: 1,
        authority_epoch: 0,
    };
    let hex = |value: Instruction| {
        value.encode().iter().map(|byte| format!("{byte:02x}")).collect::<String>()
    };
    println!("{}", serde_json::json!({
        "market_bytes": market_account_len_for_capacity(1).unwrap(),
        "init_hex": hex(init),
        "configure_hex": hex(configure),
    }));
}

fn inspect_market(path: &str) {
    let data = std::fs::read(path).unwrap();
    let profile = read_asset_oracle_profile(&data, 0).unwrap();
    assert_eq!(profile.oracle_mode, 1);
    assert_eq!(profile.oracle_leg_count, 1);
    assert_eq!(profile.oracle_leg_feeds[0], FEED);
    assert_eq!(profile.oracle_leg_prices_e6[0], 59_615_628);
    assert_eq!(profile.oracle_target_price_e6, 59_615_628);
    assert_eq!(profile.oracle_leg_publish_times[0], 1_798_559_633);
    assert_eq!(profile.oracle_target_publish_time, 1_798_559_633);
    println!("exact wrapper post-state matches SOL/USD feed, target E6 and publish time");
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("--encode-fixture") => return encode_fixture(),
        Some("--inspect-market") => return inspect_market(&args[2]),
        None => {}
        _ => panic!("unknown probe mode"),
    }
    check_rpc_snapshot();
    assert_eq!(PYTH_RECEIVER_PROGRAM_ID, CORE);
    let acceptable = fixture(NOW - 30, 1_000);
    let read = |owner: &Pubkey, data: &[u8], id: &[u8; 32]| {
        read_oracle_leg_price_from_bytes(owner, &ACCOUNT, data, id, NOW, 30, 50)
    };
    let leg = read(&CORE, &acceptable, &FEED).unwrap();
    assert_eq!((leg.price_e6, leg.price_e12, leg.publish_time),
               (123_456_999, 123_456_999_990_000, NOW - 30));
    assert_eq!(read(&PRO_COMPATIBLE, &acceptable, &FEED), Err(ProgramError::IllegalOwner));
    assert_eq!(read(&LAZER, &acceptable, &FEED), Err(ProgramError::IllegalOwner));
    assert_eq!(read(&CORE, &acceptable, &[1; 32]), Err(PercolatorError::InvalidOracleKey.into()));
    assert_eq!(read(&CORE, &acceptable[..133], &FEED), Err(ProgramError::InvalidAccountData));
    let mut partial = acceptable;
    partial[40] = 0;
    assert_eq!(read(&CORE, &partial, &FEED), Err(PercolatorError::OracleInvalid.into()));
    assert_eq!(read(&CORE, &fixture(NOW - 31, 1_000), &FEED), Err(PercolatorError::OracleStale.into()));
    assert_eq!(read(&CORE, &fixture(NOW + 1, 1_000), &FEED), Err(PercolatorError::OracleStale.into()));
    assert_eq!(read(&CORE, &fixture(NOW, 100_000_000), &FEED), Err(PercolatorError::OracleConfTooWide.into()));
    println!("wrapper host oracle reader: 1 acceptance, 8 refusals; E6={} E12={}", leg.price_e6, leg.price_e12);
}
