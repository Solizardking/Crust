//! Track G SPL token transfer with CPI, Anchor. Same checks as the raw lanes.
use anchor_lang::prelude::*;
use anchor_lang::solana_program::{
    instruction::{AccountMeta, Instruction},
    program::invoke,
};

declare_id!("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy");

pub const TOKEN: Pubkey = pubkey!("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA");

#[program]
pub mod anchor_spl_transfer {
    use super::*;

    pub fn transfer(ctx: Context<TransferAccounts>, amount: u64) -> Result<()> {
        require!(amount > 0, TransferError::AmountZero);
        let s = ctx.accounts.source.try_borrow_data()?;
        let d = ctx.accounts.destination.try_borrow_data()?;
        require!(s.len() == 165 && d.len() == 165 && s[108] == 1 && d[108] == 1, TransferError::BadTokenAccount);
        require!(s[0..32] == d[0..32], TransferError::MintMismatch);
        drop(s);
        drop(d);
        let mut data = Vec::with_capacity(9);
        data.push(3u8);
        data.extend_from_slice(&amount.to_le_bytes());
        invoke(
            &Instruction {
                program_id: TOKEN,
                accounts: vec![
                    AccountMeta::new(ctx.accounts.source.key(), false),
                    AccountMeta::new(ctx.accounts.destination.key(), false),
                    AccountMeta::new_readonly(ctx.accounts.owner.key(), true),
                ],
                data,
            },
            &[
                ctx.accounts.source.to_account_info(),
                ctx.accounts.destination.to_account_info(),
                ctx.accounts.owner.to_account_info(),
                ctx.accounts.token_program.to_account_info(),
            ],
        )?;
        Ok(())
    }
}

#[derive(Accounts)]
pub struct TransferAccounts<'info> {
    /// CHECK: classic SPL token account; owner program, size, state and mint checked in the handler.
    #[account(mut, owner = TOKEN)]
    pub source: UncheckedAccount<'info>,
    /// CHECK: classic SPL token account; owner program, size, state and mint checked in the handler.
    #[account(mut, owner = TOKEN)]
    pub destination: UncheckedAccount<'info>,
    pub owner: Signer<'info>,
    /// CHECK: pinned to the classic SPL Token program id.
    #[account(address = TOKEN)]
    pub token_program: UncheckedAccount<'info>,
}

#[error_code]
pub enum TransferError {
    #[msg("amount zero")]
    AmountZero,
    #[msg("bad token account")]
    BadTokenAccount,
    #[msg("mint mismatch")]
    MintMismatch,
}
