//! Runs consecutive blocks over several epochs in Agave's own bank with Alpenglow on, in memory. No network, keys, votes or signatures.
//! Each block names its slot, which may leave others out, and the time in nanoseconds that its footer carries.
//! Reads one JSON file, writes one JSON line for each block and one for the end. See ../../../clock_epochs.py.
use {
    base64::{Engine, prelude::BASE64_STANDARD},
    serde_json::{Map, Value, json},
    solana_account::{Account, AccountSharedData, ReadableAccount},
    solana_cluster_type::ClusterType,
    solana_epoch_schedule::EpochSchedule,
    solana_fee_calculator::FeeRateGovernor,
    solana_hash::Hash,
    solana_leader_schedule::SlotLeader,
    solana_program_binaries::bpf_loader_upgradeable_program_accounts,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_runtime::{bank::Bank, genesis_utils::*},
    solana_svm::transaction_processor::ExecutionRecordingConfig,
    solana_svm_timings::ExecuteTimings,
    solana_transaction::Transaction,
    std::str::FromStr,
};

/// The consensus key of the only validator: the generator of the curve, a public constant. Without one, Alpenglow leaves the validator
/// out from the second epoch on. Nothing here signs with it.
const CONSENSUS_KEY: [u8; 48] = [
    0x97, 0xf1, 0xd3, 0xa7, 0x31, 0x97, 0xd7, 0x94, 0x26, 0x95, 0x63, 0x8c,
    0x4f, 0xa9, 0xac, 0x0f, 0xc3, 0x68, 0x8c, 0x4f, 0x97, 0x74, 0xb9, 0x05,
    0xa1, 0x4e, 0x3a, 0x3f, 0x17, 0x1b, 0xac, 0x58, 0x6c, 0x55, 0xe8, 0x3f,
    0xf9, 0x7a, 0x1a, 0xef, 0xfb, 0x3a, 0xf0, 0x0a, 0xdb, 0x22, 0xc6, 0xbb,
];

fn key(v: &Value) -> Pubkey {
    Pubkey::from_str(v.as_str().unwrap()).unwrap()
}

fn list(v: &Value) -> &Vec<Value> {
    v.as_array().unwrap()
}

fn bytes(v: &Value) -> Vec<u8> {
    BASE64_STANDARD.decode(v.as_str().unwrap()).unwrap()
}

fn accounts(bank: &Bank, keys: &Value) -> Map<String, Value> {
    list(keys)
        .iter()
        .map(|k| {
            let found = bank.get_account(&key(k)).map(|a| {
                json!([a.lamports(), BASE64_STANDARD.encode(a.data()), a.owner().to_string(), a.executable()])
            });
            (k.as_str().unwrap().to_string(), found.unwrap_or(Value::Null))
        })
        .collect()
}

fn finish(bank: &Bank, blockhash: &Value) {
    let hash = Hash::from_str(blockhash.as_str().unwrap()).unwrap();
    while !bank.is_complete() {
        bank.register_tick_for_test(&hash);
    }
    bank.freeze();
}

fn main() {
    let path = std::env::args().nth(1).expect("usage: clock_epochs INPUT.json");
    let input: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let rent = Rent::default();
    let mut start: Vec<(Pubkey, AccountSharedData)> = Vec::new();
    for (k, a) in input["accounts"].as_object().unwrap() {
        let account = Account {
            lamports: a[0].as_u64().unwrap(),
            data: bytes(&a[1]),
            owner: key(&a[2]),
            executable: a[3].as_bool().unwrap(),
            rent_epoch: u64::MAX,
        };
        start.push((Pubkey::from_str(k).unwrap(), account.into()));
    }
    for (k, elf) in input["programs"].as_object().unwrap() {
        let program = Pubkey::from_str(k).unwrap();
        let loaded = bpf_loader_upgradeable_program_accounts(&program, &bytes(elf), &key(&input["mint"]), &rent);
        start.extend(loaded.map(|(k, a)| (k, a.into())));
    }
    let leader = SlotLeader { id: key(&input["leader"]), vote_address: key(&input["vote"]) };
    let mut genesis = create_genesis_config_with_leader_ex_no_features(
        1_000_000_000,
        &key(&input["mint"]),
        &leader.id,
        &leader.vote_address,
        &key(&input["stake"]),
        Some(CONSENSUS_KEY),
        1_000_000_000_000, // enough for what a validator pays in each epoch
        input["leader_lamports"].as_u64().unwrap(),
        FeeRateGovernor::new(input["lamports_per_signature"].as_u64().unwrap(), 0),
        rent.clone(),
        ClusterType::Development,
        start,
    );
    activate_all_features(&mut genesis);
    genesis.creation_time = input["creation_time"].as_i64().unwrap();
    let schedule = &input["schedule"];
    genesis.epoch_schedule =
        EpochSchedule::custom(schedule[0].as_u64().unwrap(), schedule[1].as_u64().unwrap(), schedule[2].as_bool().unwrap());
    let first = Bank::new_with_paths_for_tests(&genesis, None, vec![], Some(leader));
    let (mut bank, forks) = first.wrap_with_bank_forks_for_tests();
    assert!(bank.is_alpenglow());
    let hashes = list(&input["blockhashes"]);
    finish(&bank, &hashes[0]);
    println!("{}", json!({"slot": 0, "bank_hash": bank.hash().to_string(), "sysvars": accounts(&bank, &input["sysvars"]),
        "rent_per_byte": rent.minimum_balance(0) / 128, "accounts": accounts(&bank, &input["watch"])}));
    for (n, block) in list(&input["blocks"]).iter().enumerate() {
        let slot = block["slot"].as_u64().unwrap();
        bank = Bank::new_from_parent_with_bank_forks(&forks, bank, leader, slot);
        let opened = accounts(&bank, &input["sysvars"]);
        let mut results = Vec::new();
        for raw in list(&block["transactions"]) {
            let tx: Transaction = bincode::deserialize(&bytes(raw)).unwrap();
            let batch = bank.prepare_batch_for_tests(vec![tx]);
            let (done, _) = bank.load_execute_and_commit_transactions(
                &batch,
                ExecutionRecordingConfig::new_single_setting(false),
                &mut ExecuteTimings::default(),
                None,
            );
            results.push(match &done[0] {
                Ok(c) => json!([c.status.as_ref().err().map(|e| format!("{e:?}")), c.fee_details.total_fee(), c.executed_units]),
                Err(e) => json!([format!("{e:?}"), null, 0]),
            });
        }
        bank.update_clock_from_footer(block["time"].as_i64().unwrap());
        let closed = accounts(&bank, &input["sysvars"]);
        finish(&bank, &hashes[n + 1]);
        println!("{}", json!({"slot": slot, "epoch": bank.epoch(), "opened": opened, "closed": closed, "results": results,
            "bank_hash": bank.hash().to_string(), "accounts": accounts(&bank, &block["touched"])}));
    }
    println!("{}", json!({"end": accounts(&bank, &input["watch"])}));
}
