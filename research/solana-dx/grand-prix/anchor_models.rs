//! Draft local educational accounting templates, not built in this environment.
//! No token/lamport movement, oracle or lending service. Compare only a matching
//! fictional Crust model, not the SOL-transferring escrow example.
use anchor_lang::prelude::*;
declare_id!("AR8hDw8RhnmQevCoZ2B9iup95fL3NEUy6cqwtkehDZUj");
#[program]
pub mod grand_prix_models {
    use super::*;
    pub fn record_deposit(ctx: Context<ChangeEscrow>, amount: u64) -> Result<()> {
        require!(amount > 0, LabError::Amount);
        ctx.accounts.book.recorded = ctx.accounts.book.recorded.checked_add(amount).ok_or(LabError::Arithmetic)?;
        Ok(())
    }
    pub fn record_release(ctx: Context<ChangeEscrow>, amount: u64) -> Result<()> {
        require!(amount > 0, LabError::Amount);
        ctx.accounts.book.recorded = ctx.accounts.book.recorded.checked_sub(amount).ok_or(LabError::Arithmetic)?;
        Ok(())
    }
    pub fn quote_only(ctx: Context<ReadPool>, amount: u64) -> Result<()> {
        let p = &ctx.accounts.pool;
        require!(amount > 0 && p.x > 0 && p.y > 0, LabError::Amount);
        let fee = (u128::from(amount)*3/1000) as u64;
        let net = amount-fee;
        let _quote = u128::from(net)*u128::from(p.y)/(u128::from(p.x)+u128::from(net));
        // This template does not emit or record a quote yet; do not time it as a swap.
        Ok(())
    }
    pub fn record_supply(ctx: Context<ChangeLending>, amount: u64) -> Result<()> {
        require!(amount > 0, LabError::Amount);
        let book = &mut ctx.accounts.book;
        book.supplied = book.supplied.checked_add(amount).ok_or(LabError::Arithmetic)?;
        Ok(())
    }
    pub fn record_borrow(ctx: Context<ChangeLending>, amount: u64) -> Result<()> {
        require!(amount > 0, LabError::Amount);
        let book = &mut ctx.accounts.book;
        let next = book.borrowed.checked_add(amount).ok_or(LabError::Arithmetic)?;
        require!(next <= book.supplied, LabError::Amount);
        book.borrowed = next; Ok(())
    }
}
#[derive(Accounts)]
pub struct ChangeEscrow<'info> {
    #[account(mut, has_one = owner)] pub book: Account<'info, EscrowRecord>,
    pub owner: Signer<'info>,
}
#[derive(Accounts)]
pub struct ReadPool<'info> { pub pool: Account<'info, PoolRecord> }
#[derive(Accounts)]
pub struct ChangeLending<'info> {
    #[account(mut, has_one = owner)] pub book: Account<'info, LendingRecord>,
    pub owner: Signer<'info>,
}
#[account] pub struct EscrowRecord { pub owner: Pubkey, pub recorded: u64 }
#[account] pub struct PoolRecord { pub x: u64, pub y: u64 }
#[account] pub struct LendingRecord { pub owner: Pubkey, pub supplied: u64, pub borrowed: u64 }
#[error_code] pub enum LabError { Amount, Arithmetic }
