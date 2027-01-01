//! Track G liquidity pool deposits and withdrawals, Anchor. Accounting ledger only; same rules as the raw lanes.
use anchor_lang::prelude::*;

declare_id!("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy");

const MAX: u64 = 4294967295;

fn muldiv(a: u64, b: u64, c: u64) -> Result<u64> {
    require!(c != 0, LpError::Overflow);
    let r = (a as u128) * (b as u128) / (c as u128);
    require!(r <= u64::MAX as u128, LpError::Overflow);
    Ok(r as u64)
}
fn ceil_div(x: u64, d: u64) -> Result<u64> {
    require!(d != 0, LpError::Overflow);
    Ok(x / d + if x % d != 0 { 1 } else { 0 })
}
fn cmul(a: u64, b: u64) -> Result<u64> { a.checked_mul(b).ok_or(LpError::Overflow.into()) }
fn cadd(a: u64, b: u64) -> Result<u64> { a.checked_add(b).ok_or(LpError::Overflow.into()) }

#[program]
pub mod anchor_lp {
    use super::*;

    pub fn create_pool(ctx: Context<CreatePool>, fee_bps: u64, protocol_bps: u64) -> Result<()> {
        require!(fee_bps <= 1000, LpError::FeeTooHigh);
        require!(protocol_bps <= fee_bps, LpError::ProtocolAboveFee);
        let p = &mut ctx.accounts.pool;
        p.authority = ctx.accounts.authority.key();
        p.reserve_a = 0;
        p.reserve_b = 0;
        p.lp_supply = 0;
        p.bucket_a = 0;
        p.bucket_b = 0;
        p.fee_bps = fee_bps;
        p.protocol_bps = protocol_bps;
        Ok(())
    }

    pub fn open_position(ctx: Context<OpenPosition>) -> Result<()> {
        let pos = &mut ctx.accounts.position;
        pos.pool = ctx.accounts.pool.key();
        pos.holder = ctx.accounts.holder.key();
        pos.shares = 0;
        Ok(())
    }

    pub fn initial_deposit(ctx: Context<Act>, amount_a: u64, amount_b: u64, claimed_shares: u64) -> Result<()> {
        let p = &mut ctx.accounts.pool;
        let pos = &mut ctx.accounts.position;
        require!(p.lp_supply == 0 && p.reserve_a == 0 && p.reserve_b == 0, LpError::AlreadyFunded);
        require!(amount_a > 0 && amount_b > 0, LpError::AmountZero);
        require!(amount_a <= MAX && amount_b <= MAX, LpError::OutOfDomain);
        require!(claimed_shares > 0 && claimed_shares <= MAX, LpError::BadShares);
        require!(pos.shares == 0, LpError::PositionNotEmpty);
        let prod = cmul(amount_a, amount_b)?;
        require!(cmul(claimed_shares, claimed_shares)? <= prod, LpError::SharesTooHigh);
        if claimed_shares < MAX {
            require!(cmul(claimed_shares + 1, claimed_shares + 1)? > prod, LpError::SharesTooLow);
        }
        p.reserve_a = amount_a;
        p.reserve_b = amount_b;
        p.lp_supply = claimed_shares;
        pos.shares = claimed_shares;
        Ok(())
    }

    pub fn deposit(ctx: Context<Act>, amount_a: u64, max_b: u64) -> Result<()> {
        let p = &mut ctx.accounts.pool;
        let pos = &mut ctx.accounts.position;
        require!(p.lp_supply > 0 && p.reserve_a > 0 && p.reserve_b > 0, LpError::NotFunded);
        require!(amount_a > 0 && amount_a <= MAX && max_b <= MAX, LpError::OutOfDomain);
        let matched_b = ceil_div(cmul(amount_a, p.reserve_b)?, p.reserve_a)?;
        let minted = muldiv(amount_a, p.lp_supply, p.reserve_a)?;
        require!(matched_b <= MAX, LpError::OutOfDomain);
        let nra = cadd(p.reserve_a, amount_a)?;
        let nrb = cadd(p.reserve_b, matched_b)?;
        let nsup = cadd(p.lp_supply, minted)?;
        require!(nra <= MAX && nrb <= MAX && nsup <= MAX, LpError::OutOfDomain);
        require!(minted > 0, LpError::ZeroMint);
        require!(matched_b <= max_b, LpError::Slippage);
        require!(pos.shares <= p.lp_supply, LpError::PositionAboveSupply);
        let nsh = cadd(pos.shares, minted)?;
        require!(nsh <= MAX, LpError::OutOfDomain);
        p.reserve_a = nra;
        p.reserve_b = nrb;
        p.lp_supply = nsup;
        pos.shares = nsh;
        Ok(())
    }

    pub fn redeem(ctx: Context<Act>, shares: u64) -> Result<()> {
        let p = &mut ctx.accounts.pool;
        let pos = &mut ctx.accounts.position;
        require!(p.lp_supply > 0 && p.reserve_a > 0 && p.reserve_b > 0, LpError::NotFunded);
        require!(shares > 0 && shares <= MAX, LpError::BadShares);
        require!(shares <= pos.shares, LpError::InsufficientShares);
        let out_a = muldiv(shares, p.reserve_a, p.lp_supply)?;
        let out_b = muldiv(shares, p.reserve_b, p.lp_supply)?;
        require!(out_a > 0 || out_b > 0, LpError::ZeroOutput);
        p.reserve_a -= out_a;
        p.reserve_b -= out_b;
        p.lp_supply -= shares;
        pos.shares -= shares;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct CreatePool<'info> {
    #[account(zero)]
    pub pool: Account<'info, Pool>,
    pub authority: Signer<'info>,
}

#[derive(Accounts)]
pub struct OpenPosition<'info> {
    #[account(zero)]
    pub position: Account<'info, Position>,
    pub pool: Account<'info, Pool>,
    pub holder: Signer<'info>,
}

#[derive(Accounts)]
pub struct Act<'info> {
    #[account(mut)]
    pub pool: Account<'info, Pool>,
    #[account(mut, has_one = pool, has_one = holder)]
    pub position: Account<'info, Position>,
    pub holder: Signer<'info>,
}

#[account]
pub struct Pool {
    pub authority: Pubkey,
    pub reserve_a: u64,
    pub reserve_b: u64,
    pub lp_supply: u64,
    pub bucket_a: u64,
    pub bucket_b: u64,
    pub fee_bps: u64,
    pub protocol_bps: u64,
}

#[account]
pub struct Position {
    pub pool: Pubkey,
    pub holder: Pubkey,
    pub shares: u64,
}

#[error_code]
pub enum LpError {
    #[msg("fee too high")]
    FeeTooHigh,
    #[msg("protocol above fee")]
    ProtocolAboveFee,
    #[msg("already funded")]
    AlreadyFunded,
    #[msg("amount zero")]
    AmountZero,
    #[msg("out of domain")]
    OutOfDomain,
    #[msg("bad shares")]
    BadShares,
    #[msg("position not empty")]
    PositionNotEmpty,
    #[msg("shares too high")]
    SharesTooHigh,
    #[msg("shares too low")]
    SharesTooLow,
    #[msg("not funded")]
    NotFunded,
    #[msg("zero mint")]
    ZeroMint,
    #[msg("slippage")]
    Slippage,
    #[msg("position above supply")]
    PositionAboveSupply,
    #[msg("insufficient shares")]
    InsufficientShares,
    #[msg("zero output")]
    ZeroOutput,
    #[msg("overflow")]
    Overflow,
}
