//! Runs consecutive blocks in Agave's own bank, in memory. No network, keys, votes or signatures.
//! It is ../main.rs, but programs can also belong to the older loader, and the input names the slot of the last restart.
//! Reads one JSON file, writes one JSON line for each block and one for the end. See ../../../OLD-PROGRAMS.md.
use {
    base64::{Engine, prelude::BASE64_STANDARD},
    serde_json::{Map, Value, json},
    solana_account::{Account, AccountSharedData, ReadableAccount},
    solana_clock::Clock,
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
    let path = std::env::args().nth(1).expect("usage: crust-cv14-m4-agave INPUT.json");
    let input: Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let rent = Rent::default();
    let mut start: Vec<(Pubkey, AccountSharedData)> = Vec::new();
    for (k, a) in input["accounts"].as_object().unwrap() {
        start.push((
            Pubkey::from_str(k).unwrap(),
            Account {
                lamports: a[0].as_u64().unwrap(),
                data: bytes(&a[1]),
                owner: key(&a[2]),
                executable: a[3].as_bool().unwrap(),
                rent_epoch: u64::MAX,
            }
            .into(),
        ));
    }
    for (k, elf) in input["programs"].as_object().unwrap() {
        let program = Pubkey::from_str(k).unwrap();
        let loaded = bpf_loader_upgradeable_program_accounts(&program, &bytes(elf), &key(&input["mint"]), &rent);
        start.extend(loaded.map(|(k, a)| (k, a.into())));
    }
    for (k, elf) in input["loader2_programs"].as_object().unwrap() {
        let data = bytes(elf);
        let owner = Pubkey::from_str("BPFLoader2111111111111111111111111111111111").unwrap();
        start.push((Pubkey::from_str(k).unwrap(), Account { lamports: rent.minimum_balance(data.len()), data, owner, executable: true, rent_epoch: u64::MAX }.into()));
    }
    let restart = Pubkey::from_str("SysvarLastRestartS1ot1111111111111111111111").unwrap();
    let leader = SlotLeader { id: key(&input["leader"]), vote_address: key(&input["vote"]) };
    let mut genesis = create_genesis_config_with_leader_ex_no_features(
        1_000_000_000,
        &key(&input["mint"]),
        &leader.id,
        &leader.vote_address,
        &key(&input["stake"]),
        None,
        1_000_000_000,
        input["leader_lamports"].as_u64().unwrap(),
        FeeRateGovernor::new(input["lamports_per_signature"].as_u64().unwrap(), 0),
        rent.clone(),
        ClusterType::Development,
        start,
    );
    activate_all_features_tower(&mut genesis);
    genesis.creation_time = 0;
    genesis.epoch_schedule = EpochSchedule::without_warmup();
    let first = Bank::new_with_paths_for_tests(&genesis, None, vec![], Some(leader));
    let (mut bank, forks) = first.wrap_with_bank_forks_for_tests();
    let hashes = list(&input["blockhashes"]);
    finish(&bank, &hashes[0]);
    println!("{}", json!({"slot": 0, "bank_hash": bank.hash().to_string(), "capitalization": bank.capitalization(),
        "rent_per_byte": rent.minimum_balance(0) / 128, "accounts": accounts(&bank, &input["watch"])}));
    for (n, block) in list(&input["blocks"]).iter().enumerate() {
        let slot = n as u64 + 1;
        bank = Bank::new_from_parent_with_bank_forks(&forks, bank, leader, slot);
        let held = bank.get_account(&restart).unwrap();
        let slot_bytes = input["last_restart_slot"].as_u64().unwrap().to_le_bytes().to_vec();
        bank.store_account(&restart, &AccountSharedData::from(Account { data: slot_bytes, ..held.into() }));
        // Setting the Clock also makes the bank read its other runtime accounts again.
        if let Some(c) = block["clock"].as_array() {
            bank.set_sysvar_for_tests(&Clock {
                slot: c[0].as_u64().unwrap(),
                epoch_start_timestamp: c[1].as_i64().unwrap(),
                epoch: c[2].as_u64().unwrap(),
                leader_schedule_epoch: c[3].as_u64().unwrap(),
                unix_timestamp: c[4].as_i64().unwrap(),
            });
        }
        let sysvars = accounts(&bank, &input["sysvars"]);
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
        finish(&bank, &hashes[n + 1]);
        println!("{}", json!({"slot": slot, "sysvars": sysvars, "results": results, "bank_hash": bank.hash().to_string(),
            "capitalization": bank.capitalization(), "accounts": accounts(&bank, &block["touched"])}));
    }
    println!("{}", json!({"end": accounts(&bank, &input["watch"])}));
}
