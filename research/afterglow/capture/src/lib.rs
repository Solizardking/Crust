//! Writes the Alpenglow block footers of a local Agave 4.5.2 node to a file, one JSON object per line.
//! Nothing is checked or worked out here. Each line is written before the node goes on; a failed write stops the node.
#![deny(unsafe_op_in_unsafe_fn)]

use agave_geyser_plugin_interface::{block_footer::*, geyser_plugin_interface::*};
use serde_json::{Value, json};
use std::{fs::File, io::Write, sync::Mutex};

#[derive(Debug, Default)]
struct Capture {
    out: Mutex<Option<File>>,
}

fn aggregate(a: &VotesAggregate) -> Value {
    json!({"signature": hex::encode(a.signature.0), "bitmap": hex::encode(a.bitmap)})
}

impl Capture {
    fn put(&self, value: Value) -> Result<()> {
        let mut out = self.out.lock().unwrap_or_else(|_| std::process::abort());
        let Some(out) = out.as_mut() else { return Err(GeyserPluginError::Custom("not loaded".into())) };
        if out.write_all(format!("{value}\n").as_bytes()).is_err() {
            std::process::abort();
        }
        Ok(())
    }
}

impl GeyserPlugin for Capture {
    fn name(&self) -> &'static str {
        "crust-afterglow-capture"
    }

    fn on_load(&mut self, config: &str, _: bool) -> Result<()> {
        let bad = |msg: String| GeyserPluginError::ConfigFileReadError { msg };
        let config: Value = serde_json::from_slice(&std::fs::read(config)?).map_err(|e| bad(e.to_string()))?;
        let path = config["out"].as_str().ok_or_else(|| bad("out".into()))?;
        *self.out.lock().unwrap() = Some(File::options().write(true).create_new(true).open(path)?);
        Ok(())
    }

    fn notify_block_footer(&self, footer: ReplicaBlockFooterInfoVersions, bank: u64) -> Result<()> {
        let ReplicaBlockFooterInfoVersions::V0_0_2(info) = footer;
        let VersionedBlockFooter::V1(f) = info.block_footer;
        self.put(json!({
            "e": "footer", "slot": info.slot, "bank": bank, "bank_hash": f.bank_hash.to_string(),
            "final_cert": f.block_final_cert.as_ref().map(|c| json!({
                "slot": c.slot, "block_id": hex::encode(c.block_id.as_ref()),
                "final": aggregate(&c.final_aggregate), "notar": c.notar_aggregate.as_ref().map(aggregate),
            })),
        }))
    }

    fn block_footer_notifications_enabled(&self) -> bool {
        true
    }

    fn update_bank_status(&self, slot: u64, parent: Option<u64>, status: &SlotStatus, bank: u64) -> Result<()> {
        self.put(json!({"e": "status", "slot": slot, "parent": parent, "status": status.as_str(), "bank": bank}))
    }
}

#[unsafe(no_mangle)]
#[allow(improper_ctypes_definitions)]
pub extern "C" fn _create_plugin() -> *mut dyn GeyserPlugin {
    Box::into_raw(Box::new(Capture::default()))
}
