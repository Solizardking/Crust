// Prints what the pinned wrapper library itself says about the market account: the place of every named field,
// and the crank instruction with a slot the caller chose. It is an example inside the wrapper's own checkout.
use core::mem::{offset_of, size_of};
use percolator::{
    AssetStateV16Account, EngineAssetSlotV16Account, HealthCertV16Account, MarketGroupV16HeaderAccount, PortfolioAccountV16Account,
};
use percolator_prog::{
    constants::{ASSET_ORACLE_WRAPPER_LEN, HEADER_LEN, MARKET_GROUP_OFF},
    ix::{CrankObservationHint, Instruction},
    state::{market_account_len_for_capacity, AssetOracleProfileV16, WrapperConfigV16},
};

macro_rules! fields {
    ($out:ident, $base:expr, $prefix:literal, $kind:ty, $($name:ident),+) => {{
        let mut places: Vec<(usize, &str)> = vec![$((offset_of!($kind, $name), stringify!($name))),+];
        places.sort();
        for (i, (at, name)) in places.iter().enumerate() {
            let end = places.get(i + 1).map_or(size_of::<$kind>(), |next| next.0);
            $out.push(serde_json::json!([$base + at, end - at, format!("{}.{}", $prefix, name)]));
        }
    }};
}

fn crank(now_slot: u64, asset_index: u16, oracle_accounts: u8) -> String {
    let observations = vec![CrankObservationHint { asset_index, oracle_accounts }];
    Instruction::PermissionlessCrank { now_slot, observations }.encode().iter().map(|b| format!("{b:02x}")).collect()
}

fn main() {
    let group = MARKET_GROUP_OFF;
    let slot = group + MarketGroupV16HeaderAccount::dynamic_asset_slot_offset::<[u8; ASSET_ORACLE_WRAPPER_LEN]>(0).unwrap();
    let engine = slot + ASSET_ORACLE_WRAPPER_LEN;
    let mut out = Vec::new();
    fields!(out, 16, "config", WrapperConfigV16,
        marketauth, collateral_mint, secondary_collateral_mint, maintenance_fee_per_slot,
        permissionless_market_init_fee, trade_fee_base_bps, permissionless_resolve_stale_slots,
        force_close_delay_slots, last_good_oracle_slot, terminal_slab_scan_progress,
        _reserved_insurance_withdraw_max_bps, liquidation_cranker_fee_share_bps,
        maintenance_cranker_fee_share_bps, backing_trade_fee_bps_long, unit_scale, conf_filter_bps,
        backing_trade_fee_bps_short, _reserved_insurance_withdraw_deposits_only, oracle_mode,
        oracle_leg_count, oracle_leg_flags, invert, _padding0, free_market_slot_count,
        _reserved_insurance_withdraw_cooldown_slots, _reserved_last_insurance_withdraw_slot,
        max_staleness_secs, hybrid_soft_stale_slots, mark_ewma_e6, mark_ewma_last_slot,
        mark_ewma_halflife_slots, mark_min_fee, oracle_target_price_e6, oracle_target_publish_time,
        oracle_leg_feeds, oracle_leg_prices_e6, oracle_leg_publish_times, backing_trade_fee_policy_count,
        backing_trade_fee_insurance_share_bps_long, backing_trade_fee_insurance_share_bps_short,
        fee_redirect_to_market_0_bps, matcher_req_seq, next_portfolio_id);
    fields!(out, group, "market", MarketGroupV16HeaderAccount,
        market_group_id, config, asset_slot_capacity, vault, insurance, c_tot, pnl_pos_tot,
        pnl_pos_bound_tot_num, pnl_pos_bound_tot, pnl_matured_pos_tot, backing_provider_earnings_total,
        source_claim_bound_total_num, source_fresh_backing_total_num,
        source_insurance_credit_reserved_total_atoms, insurance_domain_budget_remaining_total,
        resolved_payout_blocker_count, materialized_portfolio_count, stale_certificate_count,
        b_stale_account_count, negative_pnl_account_count, risk_epoch, asset_set_epoch,
        asset_activation_count, last_asset_activation_slot, next_market_id, oracle_epoch, funding_epoch,
        slot_last, current_slot, bankruptcy_hlock_active, loss_stale_active, recovery_reason, mode,
        resolved_slot, payout_snapshot, payout_snapshot_pnl_pos_tot, payout_snapshot_captured,
        resolved_payout_ledger);
    fields!(out, slot, "profile", AssetOracleProfileV16,
        oracle_mode, oracle_leg_count, oracle_leg_flags, invert, unit_scale, conf_filter_bps,
        backing_trade_fee_bps_long, backing_trade_fee_bps_short, backing_trade_fee_insurance_share_bps_long,
        backing_trade_fee_insurance_share_bps_short, price_move_remainder_bps_num, effective_price_provenance,
        _padding0, insurance_authority, insurance_operator, backing_bucket_authority, oracle_authority,
        max_staleness_secs, hybrid_soft_stale_slots, mark_ewma_e6, mark_ewma_last_slot,
        mark_ewma_halflife_slots, mark_min_fee, oracle_target_price_e6, oracle_target_publish_time,
        last_good_oracle_slot, oracle_leg_feeds, oracle_leg_prices_e6, oracle_leg_publish_times, asset_admin,
        funding_mark_e6, funding_mark_pending_e6, funding_mark_pending_slot);
    fields!(out, engine + offset_of!(EngineAssetSlotV16Account, asset), "asset", AssetStateV16Account,
        market_id, retired_slot, lifecycle, raw_oracle_target_price, effective_price, fund_px_last, slot_last,
        a_long, a_short, k_long, k_short, f_long_num, f_short_num, kf_epoch_long, kf_epoch_short,
        k_epoch_start_long, k_epoch_start_short, f_epoch_start_long_num, f_epoch_start_short_num, b_long_num,
        b_short_num, b_epoch_start_long_num, b_epoch_start_short_num, oi_eff_long_q, oi_eff_short_q,
        raw_basis_sum_long_q, raw_basis_sum_short_q, stored_pos_count_long, stored_pos_count_short,
        stale_account_count_long, stale_account_count_short, pending_obligation_count_long,
        pending_obligation_count_short, loss_weight_sum_long, loss_weight_sum_short,
        social_loss_remainder_long_num, social_loss_remainder_short_num, social_loss_dust_long_num,
        social_loss_dust_short_num, explicit_unallocated_loss_long, explicit_unallocated_loss_short,
        epoch_long, epoch_short, mode_long, mode_short);
    let (cert, mut certificate) = (HEADER_LEN + offset_of!(PortfolioAccountV16Account, health_cert), Vec::new());
    fields!(certificate, cert, "certificate", HealthCertV16Account,
        certified_equity, certified_initial_req, certified_maintenance_req, certified_liq_deficit, certified_worst_case_loss,
        cert_oracle_epoch, cert_funding_epoch, cert_risk_epoch, cert_asset_set_epoch, active_bitmap_at_cert, valid);
    println!("{}", serde_json::json!({
        "bytes": market_account_len_for_capacity(1).unwrap(),
        "crank": crank(2, 0, 1), "crank_far_slot": crank(u64::MAX, 0, 1), "crank_other_asset": crank(2, 1, 1),
        "crank_no_price": crank(2, 0, 0), "fields": out, "portfolio_fields": certificate,
    }));
}
