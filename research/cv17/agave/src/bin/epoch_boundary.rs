//! Runs consecutive blocks over several epochs in Agave's own bank with Alpenglow on, in memory. No network, keys, votes or signatures.
//! Reads one JSON file. Writes every account of the first bank, and for each block the accounts that it changed, the sum of all lamports
//! and the bank hash. See ../../../epoch_boundary.py.
use {
    base64::{Engine, prelude::BASE64_STANDARD},
    serde_json::{Map, Value, json},
    solana_account::{Account, AccountSharedData, ReadableAccount},
    solana_cluster_type::ClusterType,
    solana_epoch_schedule::EpochSchedule,
    solana_fee_calculator::FeeRateGovernor,
    solana_hash::Hash,
    solana_leader_schedule::SlotLeader,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_runtime::{bank::Bank, genesis_utils::*},
    solana_svm::transaction_processor::ExecutionRecordingConfig,
    solana_svm_timings::ExecuteTimings,
    solana_transaction::Transaction,
    std::{str::FromStr, time::Duration},
};

fn key(v: &Value) -> Pubkey {
    Pubkey::from_str(v.as_str().unwrap()).unwrap()
}

fn list(v: &Value) -> &Vec<Value> {
    v.as_array().unwrap()
}

fn bytes(v: &Value) -> Vec<u8> {
    BASE64_STANDARD.decode(v.as_str().unwrap()).unwrap()
}

fn show(a: &AccountSharedData) -> Value {
    json!([a.lamports(), BASE64_STANDARD.encode(a.data()), a.owner().to_string(), a.executable()])
}

fn leader(v: &Value) -> SlotLeader {
    SlotLeader { id: key(&v[0]), vote_address: key(&v[1]) }
}

fn finish(bank: &Bank, blockhash: &Value) {
    let hash = Hash::from_str(blockhash.as_str().unwrap()).unwrap();
    while !bank.is_complete() {
        bank.register_tick_for_test(&hash);
    }
    bank.freeze();
}

fn main() {
    let path = std::env::args().nth(1).expect("usage: epoch_boundary INPUT.json");
    let input: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let first_leader = leader(&input["leader"]);
    let unused = Pubkey::new_from_array([1; 32]);
    let mut genesis = create_genesis_config_with_leader_ex_no_features(
        1,
        &unused,
        &first_leader.id,
        &first_leader.vote_address,
        &unused,
        None,
        0,
        1,
        FeeRateGovernor::new(input["lamports_per_signature"].as_u64().unwrap(), 0),
        Rent::default(),
        ClusterType::Development,
        vec![],
    );
    // Everybody in this chain comes from the input, also the first leader.
    genesis.accounts.remove(&unused);
    for (k, a) in input["accounts"].as_object().unwrap() {
        genesis.accounts.insert(
            Pubkey::from_str(k).unwrap(),
            Account { lamports: a[0].as_u64().unwrap(), data: bytes(&a[1]), owner: key(&a[2]), executable: false, rent_epoch: u64::MAX },
        );
    }
    activate_all_features(&mut genesis);
    genesis.creation_time = input["creation_time"].as_i64().unwrap();
    let ticks = genesis.ticks_per_slot;
    genesis.poh_config.target_tick_duration = Duration::from_millis(input["milliseconds_per_slot"].as_u64().unwrap()) / ticks as u32;
    let schedule = &input["schedule"];
    genesis.epoch_schedule =
        EpochSchedule::custom(schedule[0].as_u64().unwrap(), schedule[1].as_u64().unwrap(), schedule[2].as_bool().unwrap());
    let first = Bank::new_with_paths_for_tests(&genesis, None, vec![], Some(first_leader));
    let (mut bank, forks) = first.wrap_with_bank_forks_for_tests();
    assert!(bank.is_alpenglow());
    finish(&bank, &input["blockhash"]);
    let mut all = Map::new();
    bank.scan_all_accounts(|found| {
        if let Some((k, a, _)) = found {
            all.insert(k.to_string(), show(&a));
        }
    })
    .unwrap();
    println!("{}", json!({"bank_hash": bank.hash().to_string(), "capitalization": bank.capitalization(), "accounts": all}));
    for block in list(&input["blocks"]) {
        bank = Bank::new_from_parent_with_bank_forks(&forks, bank, leader(&block["leader"]), block["slot"].as_u64().unwrap());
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
        // What votes and the stake program would have written. Both banks are given the same bytes.
        for (k, data) in block["given"].as_object().unwrap() {
            let k = Pubkey::from_str(k).unwrap();
            let mut account = bank.get_account(&k).unwrap();
            account.set_data_from_slice(&bytes(data));
            bank.store_account(&k, &account);
        }
        bank.update_clock_from_footer(block["time"].as_i64().unwrap());
        finish(&bank, &block["blockhash"]);
        let changed: Map<String, Value> =
            bank.get_all_accounts_modified_since_parent().iter().map(|(k, a)| (k.to_string(), show(a))).collect();
        println!("{}", json!({"slot": bank.slot(), "epoch": bank.epoch(), "height": bank.block_height(), "results": results, "changed": changed,
            "capitalization": bank.capitalization(), "bank_hash": bank.hash().to_string()}));
    }
}
