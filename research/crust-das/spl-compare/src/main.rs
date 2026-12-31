//! Reads accounts from stdin, one per line: `legacy|2022 mint|account HEX`, and prints for each what the
//! published SPL crates read in it, as one line of JSON, or `null` when they refuse it.
use serde_json::{json, Map, Value};
use solana_program_option::COption;
use solana_program_pack::Pack;
use spl_token_2022_interface::extension::{
    group_member_pointer::GroupMemberPointer, group_pointer::GroupPointer, immutable_owner::ImmutableOwner,
    interest_bearing_mint::InterestBearingConfig, memo_transfer::MemoTransfer, metadata_pointer::MetadataPointer,
    mint_close_authority::MintCloseAuthority, non_transferable::{NonTransferable, NonTransferableAccount},
    scaled_ui_amount::ScaledUiAmountConfig, transfer_fee::{TransferFee, TransferFeeAmount, TransferFeeConfig},
    BaseState, BaseStateWithExtensions, ExtensionType, StateWithExtensions,
};
use spl_token_metadata_interface::state::TokenMetadata;
use std::io::{BufRead, Write};

type Refused = Box<dyn std::error::Error>;

fn option<T: ToString>(value: COption<T>) -> Value {
    match value {
        COption::Some(value) => json!(value.to_string()),
        COption::None => Value::Null,
    }
}

macro_rules! key {
    ($value:expr) => {
        $value.get().map(|key| key.to_string())
    };
}

macro_rules! mint {
    ($mint:expr) => {
        json!({"mint_authority": option($mint.mint_authority), "supply": $mint.supply, "decimals": $mint.decimals,
               "freeze_authority": option($mint.freeze_authority)})
    };
}

macro_rules! account {
    ($account:expr) => {
        json!({"mint": $account.mint.to_string(), "owner": $account.owner.to_string(), "public_amount": $account.amount,
               "delegate": option($account.delegate), "frozen": $account.is_frozen(), "delegated_amount": $account.delegated_amount,
               "is_native": match $account.is_native { COption::Some(rent) => json!(rent), COption::None => Value::Null },
               "close_authority": option($account.close_authority)})
    };
}

fn fee(fee: &TransferFee) -> Value {
    json!({"epoch": u64::from(fee.epoch), "maximum_fee": u64::from(fee.maximum_fee),
           "transfer_fee_basis_points": u16::from(fee.transfer_fee_basis_points)})
}

fn extensions<S: BaseState + Pack>(state: &StateWithExtensions<S>) -> Result<Value, Refused> {
    let mut read = Map::new();
    for kind in state.get_extension_types()? {
        let value = match kind {
            ExtensionType::TransferFeeConfig => {
                let e = state.get_extension::<TransferFeeConfig>()?;
                json!({"transfer_fee_config_authority": key!(e.transfer_fee_config_authority),
                       "withdraw_withheld_authority": key!(e.withdraw_withheld_authority),
                       "withheld_amount": u64::from(e.withheld_amount),
                       "older_transfer_fee": fee(&e.older_transfer_fee), "newer_transfer_fee": fee(&e.newer_transfer_fee)})
            }
            ExtensionType::TransferFeeAmount => {
                json!({"withheld_amount": u64::from(state.get_extension::<TransferFeeAmount>()?.withheld_amount)})
            }
            ExtensionType::MintCloseAuthority => {
                json!({"close_authority": key!(state.get_extension::<MintCloseAuthority>()?.close_authority)})
            }
            ExtensionType::NonTransferable => {
                state.get_extension::<NonTransferable>()?;
                json!({"enabled": true})
            }
            ExtensionType::NonTransferableAccount => {
                state.get_extension::<NonTransferableAccount>()?;
                json!({"enabled": true})
            }
            ExtensionType::ImmutableOwner => {
                state.get_extension::<ImmutableOwner>()?;
                json!({"enabled": true})
            }
            ExtensionType::MemoTransfer => {
                json!({"require_incoming_transfer_memos":
                       bool::from(state.get_extension::<MemoTransfer>()?.require_incoming_transfer_memos)})
            }
            ExtensionType::InterestBearingConfig => {
                let e = state.get_extension::<InterestBearingConfig>()?;
                json!({"rate_authority": key!(e.rate_authority), "initialization_timestamp": i64::from(e.initialization_timestamp),
                       "pre_update_average_rate": i16::from(e.pre_update_average_rate),
                       "last_update_timestamp": i64::from(e.last_update_timestamp), "current_rate": i16::from(e.current_rate)})
            }
            ExtensionType::MetadataPointer => {
                let e = state.get_extension::<MetadataPointer>()?;
                json!({"authority": key!(e.authority), "target_address": key!(e.metadata_address)})
            }
            ExtensionType::GroupPointer => {
                let e = state.get_extension::<GroupPointer>()?;
                json!({"authority": key!(e.authority), "target_address": key!(e.group_address)})
            }
            ExtensionType::GroupMemberPointer => {
                let e = state.get_extension::<GroupMemberPointer>()?;
                json!({"authority": key!(e.authority), "target_address": key!(e.member_address)})
            }
            ExtensionType::ScaledUiAmount => {
                let e = state.get_extension::<ScaledUiAmountConfig>()?;
                json!({"authority": key!(e.authority), "multiplier_f64_bits_hex": format!("{:016x}", u64::from_le_bytes(e.multiplier.0)),
                       "new_multiplier_effective_timestamp": i64::from(e.new_multiplier_effective_timestamp),
                       "new_multiplier_f64_bits_hex": format!("{:016x}", u64::from_le_bytes(e.new_multiplier.0))})
            }
            ExtensionType::TokenMetadata => {
                let e = state.get_variable_len_extension::<TokenMetadata>()?;
                json!({"update_authority": key!(e.update_authority), "mint": e.mint.to_string(), "name": e.name, "symbol": e.symbol,
                       "uri": e.uri, "additional_metadata": e.additional_metadata})
            }
            _ => Value::Null, // read as "there is one"; the decoder lists it as unsupported
        };
        read.insert(u16::from(kind).to_string(), value);
    }
    Ok(Value::Object(read))
}

fn read(program: &str, kind: &str, data: &[u8]) -> Result<Value, Refused> {
    Ok(match (program, kind) {
        ("legacy", "mint") => mint!(spl_token_interface::state::Mint::unpack(data)?),
        ("legacy", "account") => account!(spl_token_interface::state::Account::unpack(data)?),
        ("2022", "mint") => {
            let state = StateWithExtensions::<spl_token_2022_interface::state::Mint>::unpack(data)?;
            let mut out = mint!(state.base);
            out["extensions"] = extensions(&state)?;
            out
        }
        ("2022", "account") => {
            let state = StateWithExtensions::<spl_token_2022_interface::state::Account>::unpack(data)?;
            let mut out = account!(state.base);
            out["extensions"] = extensions(&state)?;
            out
        }
        _ => panic!("unknown account {program} {kind}"),
    })
}

fn main() {
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut words = line.split(' ');
        let (program, kind, hex) = (words.next().unwrap(), words.next().unwrap(), words.next().unwrap());
        let data: Vec<u8> = (0..hex.len()).step_by(2).map(|at| u8::from_str_radix(&hex[at..at + 2], 16).unwrap()).collect();
        writeln!(out, "{}", read(program, kind, &data).unwrap_or(Value::Null)).unwrap();
    }
}
