//! Track G escrow settlement (SOL), Anchor. Same rules as the raw lanes.
use anchor_lang::prelude::*;
use anchor_lang::system_program;

declare_id!("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy");

const SIZE: u64 = 80;
const RESERVE: u64 = 6960 * (SIZE + 128);

#[program]
pub mod anchor_escrow {
    use super::*;

    pub fn open(ctx: Context<Open>, seller: Pubkey, amount: u64) -> Result<()> {
        require!(amount > 0, EscrowError::AmountZero);
        system_program::transfer(
            CpiContext::new(
                ctx.accounts.system_program.key(),
                system_program::Transfer { from: ctx.accounts.buyer.to_account_info(), to: ctx.accounts.deal.to_account_info() },
            ),
            amount,
        )?;
        let deal_lamports = ctx.accounts.deal.to_account_info().lamports();
        require!(deal_lamports >= RESERVE.checked_add(amount).ok_or(EscrowError::Overflow)?, EscrowError::Underfunded);
        let d = &mut ctx.accounts.deal;
        d.buyer = ctx.accounts.buyer.key();
        d.seller = seller;
        d.amount = amount;
        Ok(())
    }

    pub fn release(ctx: Context<Release>) -> Result<()> {
        let amount = ctx.accounts.deal.amount;
        let deal = ctx.accounts.deal.to_account_info();
        let seller = ctx.accounts.seller.to_account_info();
        let total = deal.lamports();
        let to_buyer = total.checked_sub(amount).ok_or(EscrowError::Overflow)?;
        **seller.try_borrow_mut_lamports()? = seller.lamports().checked_add(amount).ok_or(EscrowError::Overflow)?;
        **deal.try_borrow_mut_lamports()? = to_buyer;
        Ok(())
    }

    pub fn refund(ctx: Context<Refund>) -> Result<()> {
        Ok(())
    }
}

#[derive(Accounts)]
pub struct Open<'info> {
    #[account(zero)]
    pub deal: Account<'info, Deal>,
    #[account(mut)]
    pub buyer: Signer<'info>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct Release<'info> {
    #[account(mut, close = buyer, has_one = buyer, has_one = seller)]
    pub deal: Account<'info, Deal>,
    #[account(mut)]
    pub buyer: Signer<'info>,
    /// CHECK: address checked by has_one = seller; receives lamports only.
    #[account(mut)]
    pub seller: UncheckedAccount<'info>,
}

#[derive(Accounts)]
pub struct Refund<'info> {
    #[account(mut, close = buyer, has_one = buyer, has_one = seller)]
    pub deal: Account<'info, Deal>,
    pub seller: Signer<'info>,
    /// CHECK: address checked by has_one = buyer; receives lamports only.
    #[account(mut)]
    pub buyer: UncheckedAccount<'info>,
}

#[account]
pub struct Deal {
    pub buyer: Pubkey,
    pub seller: Pubkey,
    pub amount: u64,
}

#[error_code]
pub enum EscrowError {
    #[msg("amount zero")]
    AmountZero,
    #[msg("underfunded")]
    Underfunded,
    #[msg("overflow")]
    Overflow,
}
