//! Track G staking reward accounting, Anchor. Same rules as the raw lanes.
use anchor_lang::prelude::*;

declare_id!("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy");

fn muldiv(a: u64, b: u64, c: u64) -> Result<u64> {
    require!(c != 0, StakeError::Overflow);
    let r = (a as u128) * (b as u128) / (c as u128);
    require!(r <= u64::MAX as u128, StakeError::Overflow);
    Ok(r as u64)
}

fn settle(s: &mut Stake, epoch: u64) -> Result<u64> {
    require!(epoch >= s.last_epoch, StakeError::EpochBackwards);
    let w = muldiv(s.staked, epoch - s.last_epoch, 1000)?;
    s.rewards.checked_add(w).ok_or(StakeError::Overflow.into())
}

#[program]
pub mod anchor_staking {
    use super::*;

    pub fn open(ctx: Context<Open>, pool: u64, epoch: u64) -> Result<()> {
        let s = &mut ctx.accounts.s;
        s.owner = ctx.accounts.owner.key();
        s.staked = 0;
        s.rewards = 0;
        s.last_epoch = epoch;
        s.pool = pool;
        Ok(())
    }

    pub fn stake(ctx: Context<Act>, amount: u64, epoch: u64) -> Result<()> {
        let s = &mut ctx.accounts.s;
        require_keys_eq!(ctx.accounts.owner.key(), s.owner, StakeError::WrongOwner);
        require!(amount > 0, StakeError::AmountZero);
        let r = settle(s, epoch)?;
        s.staked = s.staked.checked_add(amount).ok_or(StakeError::Overflow)?;
        s.rewards = r;
        s.last_epoch = epoch;
        Ok(())
    }

    pub fn unstake(ctx: Context<Act>, amount: u64, epoch: u64) -> Result<()> {
        let s = &mut ctx.accounts.s;
        require_keys_eq!(ctx.accounts.owner.key(), s.owner, StakeError::WrongOwner);
        require!(amount > 0, StakeError::AmountZero);
        require!(amount <= s.staked, StakeError::InsufficientStake);
        let r = settle(s, epoch)?;
        s.staked -= amount;
        s.rewards = r;
        s.last_epoch = epoch;
        Ok(())
    }

    pub fn claim(ctx: Context<Act>, amount: u64, epoch: u64) -> Result<()> {
        let s = &mut ctx.accounts.s;
        require_keys_eq!(ctx.accounts.owner.key(), s.owner, StakeError::WrongOwner);
        require!(amount > 0, StakeError::AmountZero);
        let r = settle(s, epoch)?;
        require!(r >= amount, StakeError::InsufficientRewards);
        require!(s.pool >= amount, StakeError::InsufficientPool);
        s.rewards = r - amount;
        s.pool -= amount;
        s.last_epoch = epoch;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct Open<'info> {
    #[account(zero)]
    pub s: Account<'info, Stake>,
    pub owner: Signer<'info>,
}

#[derive(Accounts)]
pub struct Act<'info> {
    #[account(mut)]
    pub s: Account<'info, Stake>,
    pub owner: Signer<'info>,
}

#[account]
pub struct Stake {
    pub owner: Pubkey,
    pub staked: u64,
    pub rewards: u64,
    pub last_epoch: u64,
    pub pool: u64,
}

#[error_code]
pub enum StakeError {
    #[msg("amount zero")]
    AmountZero,
    #[msg("epoch backwards")]
    EpochBackwards,
    #[msg("insufficient stake")]
    InsufficientStake,
    #[msg("insufficient rewards")]
    InsufficientRewards,
    #[msg("insufficient pool")]
    InsufficientPool,
    #[msg("wrong owner")]
    WrongOwner,
    #[msg("overflow")]
    Overflow,
}
