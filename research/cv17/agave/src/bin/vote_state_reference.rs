//! Upstream read-only deserialization reference. No bank, vote or signing.
//! stdin JSON lines: {"key": base58, "data_hex": hex}; stdout JSON lines.
use serde_json::{json, Value};
use solana_pubkey::Pubkey;
use solana_vote_interface::state::VoteStateV4;
use solana_stake_interface::state::StakeStateV2;
use std::io::{stdin, BufRead};
use std::str::FromStr;

fn decode_hex(s: &str) -> Result<Vec<u8>, String> {
    if !s.is_ascii() || s.len() % 2 != 0 || s.len() > 7524 { return Err("bad hex length".into()); }
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i+2],16).map_err(|e| e.to_string())).collect()
}
fn hex(data: &[u8]) -> String { data.iter().map(|b| format!("{b:02x}")).collect() }

fn run(value: Value) -> Result<Value,String> {
    let data=decode_hex(value["data_hex"].as_str().ok_or("data_hex")?)?;
    match value["kind"].as_str() {
        Some("vote") => {
            let pk=Pubkey::from_str(value["key"].as_str().ok_or("key")?).map_err(|e|e.to_string())?;
            let v=VoteStateV4::deserialize(&data,&pk).map_err(|e|format!("{e:?}"))?;
            Ok(json!({"version":"V4","node":v.node_pubkey.to_string(),
                "withdrawer":v.authorized_withdrawer.to_string(),
                "inflation_rewards_collector":v.inflation_rewards_collector.to_string(),
                "block_revenue_collector":v.block_revenue_collector.to_string(),
                "inflation_commission_bps":v.inflation_rewards_commission_bps,
                "block_commission_bps":v.block_revenue_commission_bps,
                "pending_delegator_rewards":v.pending_delegator_rewards,
                "bls_pubkey_compressed":v.bls_pubkey_compressed.as_ref().map(|b|hex(b)),
                "votes":v.votes.iter().map(|x|json!({"latency":x.latency,"slot":x.slot(),"confirmation_count":x.confirmation_count()})).collect::<Vec<_>>(),
                "root":v.root_slot,
                "root_equals_first_vote":v.votes.front().map(|x|Some(x.slot())==v.root_slot).unwrap_or(false),
                "authorized_voters":v.authorized_voters.iter().map(|(epoch,key)|json!({"epoch":epoch,"pubkey":key.to_string()})).collect::<Vec<_>>(),
                "epoch_credits":v.epoch_credits.iter().map(|(epoch,credits,previous)|json!({"epoch":epoch,"credits":credits,"previous_credits":previous})).collect::<Vec<_>>(),
                "last_timestamp":{"slot":v.last_timestamp.slot,"unix_timestamp":v.last_timestamp.timestamp}}))
        }
        Some("stake") => {
            let state: StakeStateV2=bincode::deserialize(&data).map_err(|e|e.to_string())?;
            match state {
                StakeStateV2::Stake(m,s,flags) => {
                    let d=s.delegation;
                    // Serialize flags alone to preserve its private byte representation.
                    let flag=bincode::serialize(&flags).map_err(|e|e.to_string())?;
                    if flag.len()!=1 {return Err("stake flags length".into());}
                    #[allow(deprecated)]
                    Ok(json!({"version":"StakeStateV2::Stake","stored_rent_reserve":m.rent_exempt_reserve,
                        "staker":m.authorized.staker.to_string(),"withdrawer":m.authorized.withdrawer.to_string(),
                        "lockup":{"unix_timestamp":m.lockup.unix_timestamp,"epoch":m.lockup.epoch,"custodian":m.lockup.custodian.to_string()},
                        "delegated_vote_account":d.voter_pubkey.to_string(),"delegated_lamports":d.stake,
                        "activation_epoch":d.activation_epoch,"deactivation_epoch":d.deactivation_epoch,
                        "bootstrap_epoch_marker":d.activation_epoch==u64::MAX,
                        "not_deactivated_epoch_marker":d.deactivation_epoch==u64::MAX,
                        "reserved_hex":hex(&d._reserved),"credits_observed":s.credits_observed,"flags":flag[0]}))
                }
                _ => Err("not delegated stake".into()),
            }
        }
        _ => Err("unsupported kind".into())
    }
}
fn main() {
    for line in stdin().lock().lines() {
        let answer=line.map_err(|e|e.to_string()).and_then(|l|serde_json::from_str(&l).map_err(|e|e.to_string())).and_then(run);
        println!("{}",match answer {Ok(v)=>json!({"ok":true,"state":v}),Err(e)=>json!({"ok":false,"reason":e})});
    }
}
