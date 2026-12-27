// Fictional single-owner unit ledger, not an asset-handling program.
use anchor_lang::prelude::*;
declare_id!("4MfyR4G3NWfVRDWo6iNAHDBZqWMgwZX6FNtMqEW3a9JT");
#[program]
pub mod share_model_anchor {
    use super::*;
    pub fn initialize(ctx: Context<Init>, units:u64) -> Result<()> {
        require!(units>0, ModelError::Domain);
        let p=&mut ctx.accounts.pool;
        p.owner=ctx.accounts.owner.key(); p.assets=units; p.supply=units;
        Ok(())
    }
    pub fn credit_units(ctx: Context<Update>, units:u64) -> Result<()> {
        let p=&mut ctx.accounts.pool;
        require!(units>0 && p.supply>0 && p.assets>=p.supply, ModelError::Domain);
        p.assets=p.assets.checked_add(units).ok_or(ModelError::Arithmetic)?;
        Ok(())
    }
    pub fn deposit(ctx: Context<Update>, units:u64) -> Result<()> {
        let p=&mut ctx.accounts.pool;
        require!(units>0 && p.supply>0 && p.assets>=p.supply, ModelError::Domain);
        let minted=u64::try_from((units as u128)*(p.supply as u128)/(p.assets as u128)).map_err(|_|ModelError::Arithmetic)?;
        require!(minted>0 && minted<=units, ModelError::Domain);
        p.assets=p.assets.checked_add(units).ok_or(ModelError::Arithmetic)?;
        p.supply=p.supply.checked_add(minted).ok_or(ModelError::Arithmetic)?;
        Ok(())
    }
    pub fn exit_all(ctx: Context<Update>) -> Result<()> {
        let p=&mut ctx.accounts.pool; p.assets=0; p.supply=0; Ok(())
    }
}
#[derive(Accounts)]
pub struct Init<'info> {
    #[account(zero, signer)]
    pub pool: Account<'info,Pool>,
    pub owner: Signer<'info>,
}
#[derive(Accounts)]
pub struct Update<'info> {
    #[account(mut, has_one=owner)]
    pub pool: Account<'info,Pool>,
    pub owner: Signer<'info>,
}
#[account]
pub struct Pool {pub owner:Pubkey, pub assets:u64, pub supply:u64}
#[error_code]
pub enum ModelError { Domain, Arithmetic }
