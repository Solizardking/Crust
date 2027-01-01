//! Track G vesting withdrawal, Anchor (idiomatic: 8-byte discriminators, typed accounts). Same rules as the raw lanes.
use anchor_lang::prelude::*;

declare_id!("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy");

fn muldiv(a: u64, b: u64, c: u64) -> Result<u64> {
    require!(c != 0, VestError::Overflow);
    let r = (a as u128) * (b as u128) / (c as u128);
    require!(r <= u64::MAX as u128, VestError::Overflow);
    Ok(r as u64)
}

#[program]
pub mod anchor_vesting {
    use super::*;

    pub fn open(ctx: Context<Open>, total: u64, start: u64, cliff: u64, duration: u64) -> Result<()> {
        require!(total > 0, VestError::TotalZero);
        require!(duration > 0, VestError::DurationZero);
        require!(cliff >= start, VestError::CliffBeforeStart);
        let end = start.checked_add(duration).ok_or(VestError::Overflow)?;
        require!(cliff <= end, VestError::CliffAfterEnd);
        let v = &mut ctx.accounts.v;
        v.beneficiary = ctx.accounts.beneficiary.key();
        v.total = total;
        v.withdrawn = 0;
        v.start = start;
        v.cliff = cliff;
        v.duration = duration;
        Ok(())
    }

    pub fn withdraw(ctx: Context<Withdraw>, now: u64, amount: u64) -> Result<()> {
        let v = &mut ctx.accounts.v;
        require_keys_eq!(ctx.accounts.beneficiary.key(), v.beneficiary, VestError::WrongBeneficiary);
        require!(amount > 0, VestError::AmountZero);
        let end = v.start.checked_add(v.duration).ok_or(VestError::Overflow)?;
        let vested = if now < v.cliff { 0 } else if now >= end { v.total } else { muldiv(v.total, now - v.start, v.duration)? };
        require!(vested >= v.withdrawn, VestError::NothingVested);
        require!(amount <= vested - v.withdrawn, VestError::ExceedsVested);
        v.withdrawn = v.withdrawn.checked_add(amount).ok_or(VestError::Overflow)?;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct Open<'info> {
    #[account(zero)]
    pub v: Account<'info, Vest>,
    pub beneficiary: Signer<'info>,
}

#[derive(Accounts)]
pub struct Withdraw<'info> {
    #[account(mut)]
    pub v: Account<'info, Vest>,
    pub beneficiary: Signer<'info>,
}

#[account]
pub struct Vest {
    pub beneficiary: Pubkey,
    pub total: u64,
    pub withdrawn: u64,
    pub start: u64,
    pub cliff: u64,
    pub duration: u64,
}

#[error_code]
pub enum VestError {
    #[msg("total zero")]
    TotalZero,
    #[msg("duration zero")]
    DurationZero,
    #[msg("cliff before start")]
    CliffBeforeStart,
    #[msg("cliff after end")]
    CliffAfterEnd,
    #[msg("amount zero")]
    AmountZero,
    #[msg("vested below withdrawn")]
    NothingVested,
    #[msg("exceeds vested")]
    ExceedsVested,
    #[msg("wrong beneficiary")]
    WrongBeneficiary,
    #[msg("overflow")]
    Overflow,
}
