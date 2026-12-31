//! Writes down what Agave tells a Geyser plugin, in the order in which it is told, one JSON object per line. Nothing is worked out here.
//!
//! Every call is written before it returns, so the validator waits for the file: that is the back pressure, and nothing is dropped. If a
//! write fails, the process stops. The last line may be cut short if the node is killed, and is then to be ignored.
#![deny(unsafe_op_in_unsafe_fn)]

use agave_geyser_plugin_interface::geyser_plugin_interface::*;
use base64::{Engine, engine::general_purpose::STANDARD};
use serde_json::{Value, json};
use std::{fs::File, io::Write, sync::Mutex};

const RUSTC: &str = "1.99.1";
const INTERFACE: &str = "6.0.0";

#[derive(Debug, Default)]
struct Source {
    out: Mutex<Option<File>>,
}

fn key(raw: &[u8]) -> String {
    bs58::encode(raw).into_string()
}

impl Source {
    fn put(&self, value: Value) -> Result<()> {
        let mut out = self.out.lock().unwrap_or_else(|_| std::process::abort());
        let Some(out) = out.as_mut() else { return Err(GeyserPluginError::Custom("not loaded".into())) };
        let mut line = value.to_string();
        line.push('\n');
        if let Err(why) = out.write_all(line.as_bytes()) {
            // An error that is returned is only logged by the validator, and the capture would have a hole that nobody sees.
            eprintln!("crust-geyser-source: {why}");
            std::process::abort();
        }
        Ok(())
    }

    fn account(&self, account: ReplicaAccountInfoVersions, slot: u64, bank: Option<u64>) -> Result<()> {
        // Agave 4.5.2 sends this version. Another one is not guessed at: its line makes the capture unusable.
        let ReplicaAccountInfoVersions::V0_0_3(a) = account else {
            return self.put(json!({"e": "unknown", "what": "account of another version", "slot": slot}));
        };
        self.put(json!({
            "e": if bank.is_some() { "write" } else { "start" }, "slot": slot, "bank": bank, "pubkey": key(a.pubkey), "owner": key(a.owner),
            "lamports": a.lamports, "executable": a.executable, "rent_epoch": a.rent_epoch, "data": STANDARD.encode(a.data),
            "write_version": a.write_version, "transaction": a.txn.map(|t| t.signature().to_string()),
        }))
    }
}

impl GeyserPlugin for Source {
    fn name(&self) -> &'static str {
        "crust-geyser-source"
    }

    /// The configuration needs `out`, a file that does not exist yet, and `session`, a name for this run.
    fn on_load(&mut self, config: &str, reload: bool) -> Result<()> {
        let bad = |msg: String| GeyserPluginError::ConfigFileReadError { msg };
        let config: Value = serde_json::from_slice(&std::fs::read(config)?).map_err(|e| bad(e.to_string()))?;
        let (Some(path), Some(session)) = (config["out"].as_str(), config["session"].as_str()) else { return Err(bad("out and session".into())) };
        let file = File::options().write(true).create_new(true).open(path)?;
        *self.out.lock().unwrap() = Some(file);
        self.put(json!({"e": "session", "session": session, "reload": reload, "interface": INTERFACE, "rustc": RUSTC}))
    }

    fn on_unload(&mut self) {
        if let Some(out) = self.out.lock().unwrap().take() {
            let _ = out.sync_all();
        }
    }

    fn update_account_from_snapshot(&self, account: ReplicaAccountInfoVersions, slot: u64) -> Result<()> {
        self.account(account, slot, None)
    }

    fn update_account_for_bank(&self, account: ReplicaAccountInfoVersions, slot: u64, bank: u64) -> Result<()> {
        self.account(account, slot, Some(bank))
    }

    fn notify_end_of_startup(&self) -> Result<()> {
        self.put(json!({"e": "started"}))
    }

    fn update_bank_status(&self, slot: u64, parent: Option<u64>, status: &SlotStatus, bank: u64) -> Result<()> {
        self.put(json!({"e": "status", "slot": slot, "parent": parent, "status": status.as_str(), "bank": bank}))
    }

    fn update_slot_status(&self, slot: u64, parent: Option<u64>, status: &SlotStatus) -> Result<()> {
        self.put(json!({"e": "status", "slot": slot, "parent": parent, "status": status.as_str(), "bank": null}))
    }

    fn notify_transaction_for_bank(&self, transaction: ReplicaTransactionInfoVersions, slot: u64, bank: u64) -> Result<()> {
        let ReplicaTransactionInfoVersions::V0_0_4(t) = transaction;
        let wire = bincode::serialize(t.transaction).map_err(|e| GeyserPluginError::TransactionUpdateError { msg: e.to_string() })?;
        self.put(json!({"e": "transaction", "slot": slot, "bank": bank, "signature": t.signature.to_string(), "index": t.index,
                        "vote": t.is_vote, "failed": t.transaction_status_meta.status.is_err(), "wire": STANDARD.encode(wire)}))
    }

    fn notify_block_metadata_for_bank(&self, block: ReplicaBlockInfoVersions, bank: u64) -> Result<()> {
        let ReplicaBlockInfoVersions::V0_0_5(b) = block;
        self.put(json!({"e": "block", "slot": b.slot, "bank": bank, "blockhash": b.blockhash, "parent_slot": b.parent_slot,
                        "previous_blockhash": b.parent_blockhash, "transactions": b.executed_transaction_count, "height": b.block_height}))
    }

    fn transaction_notifications_enabled(&self) -> bool {
        true
    }
}

/// What the validator calls to get the plugin.
#[unsafe(no_mangle)]
#[allow(improper_ctypes_definitions)]
pub extern "C" fn _create_plugin() -> *mut dyn GeyserPlugin {
    Box::into_raw(Box::new(Source::default()))
}
