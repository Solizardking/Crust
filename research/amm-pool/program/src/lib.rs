//! A pool of two SPL tokens. Anybody may create one, trade in it, add tokens and take their share out again.
//!
//! There is no owner, no administrator and no pause. Only the pool's own address can move its tokens, and only through `swap` and
//! `remove`. Token-2022 mints are refused, because their fees and hooks would change the amounts. Nobody has audited this.
#![no_std]

pub mod math;

use pinocchio::{
    account_info::AccountInfo,
    instruction::{Seed, Signer},
    program_error::ProgramError,
    pubkey::{find_program_address, Pubkey},
    sysvars::{rent::Rent, Sysvar},
    ProgramResult,
};
use pinocchio_system::instructions::{Allocate, Assign, CreateAccount, Transfer as Lamports};
use pinocchio_token::{
    instructions::{Burn, InitializeAccount3, InitializeMint2, MintTo, Transfer},
    state::{Mint, TokenAccount},
};

pinocchio::program_entrypoint!(process, 16);
pinocchio::no_allocator!();

#[cfg(target_os = "solana")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    // A sum that does not fit ends here, and the whole transaction is undone.
    unsafe { pinocchio::syscalls::abort() }
}

/// Magic, pool bump, two mints, two vaults, the mint of the shares, two reserves.
pub const POOL_LEN: usize = 192;
const MAGIC: &[u8; 8] = b"CRUSTP01";
const MINT_X: usize = 16;
const MINT_Y: usize = 48;
const VAULT_X: usize = 80;
const VAULT_Y: usize = 112;
const SHARES: usize = 144;
const RESERVE_X: usize = 176;
const RESERVE_Y: usize = 184;

/// They start at 101, so that nobody takes them for an error of the token program.
#[repr(u32)]
enum Refused {
    /// An account is missing, repeated, not the pool's, or of another program.
    Account = 101,
    /// The numbers do not work: zero, too large, or too small to give anything.
    Amount = 102,
    /// The result is worse than the limit that the caller set.
    Limit = 103,
    /// The two mints are the same, in the wrong order, or not of the SPL Token program.
    Mints = 104,
    /// The wallet already has the test tokens it may take.
    Enough = 105,
}

impl From<Refused> for ProgramError {
    fn from(reason: Refused) -> Self {
        ProgramError::Custom(reason as u32)
    }
}

fn need(true_: bool, reason: Refused) -> ProgramResult {
    if true_ { Ok(()) } else { Err(reason.into()) }
}

fn process(program: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    let (tag, rest) = data.split_first().ok_or(ProgramError::InvalidInstructionData)?;
    match (tag, rest.len()) {
        (0, 0) => create(program, accounts),
        (1, 24) => add(program, accounts, number(rest, 0), number(rest, 8), number(rest, 16)),
        (2, 24) => remove(program, accounts, number(rest, 0), number(rest, 8), number(rest, 16)),
        (3, 16) => swap(program, accounts, number(rest, 0), number(rest, 8)),
        #[cfg(feature = "test-tokens")]
        (4, 0) => test_tokens(program, accounts),
        _ => Err(ProgramError::InvalidInstructionData),
    }
}

fn number(data: &[u8], at: usize) -> u64 {
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&data[at..at + 8]);
    u64::from_le_bytes(bytes)
}

struct Pool {
    bump: [u8; 1],
    mint_x: Pubkey,
    mint_y: Pubkey,
    vault_x: Pubkey,
    vault_y: Pubkey,
    shares: Pubkey,
    x: u64,
    y: u64,
}

impl Pool {
    fn read(program: &Pubkey, account: &AccountInfo) -> Result<Self, ProgramError> {
        // Only this program can write an account it owns, and it writes the magic only in `create`.
        need(account.is_owned_by(program) && account.data_len() == POOL_LEN && account.is_writable(), Refused::Account)?;
        let data = account.try_borrow_data()?;
        need(&data[..8] == MAGIC, Refused::Account)?;
        let key = |at: usize| {
            let mut key = [0; 32];
            key.copy_from_slice(&data[at..at + 32]);
            key
        };
        Ok(Self {
            bump: [data[8]], mint_x: key(MINT_X), mint_y: key(MINT_Y), vault_x: key(VAULT_X), vault_y: key(VAULT_Y), shares: key(SHARES),
            x: number(&data, RESERVE_X), y: number(&data, RESERVE_Y),
        })
    }

    fn keep(&self, account: &AccountInfo, x: u64, y: u64) -> ProgramResult {
        let mut data = account.try_borrow_mut_data()?;
        data[RESERVE_X..RESERVE_X + 8].copy_from_slice(&x.to_le_bytes());
        data[RESERVE_Y..RESERVE_Y + 8].copy_from_slice(&y.to_le_bytes());
        Ok(())
    }

    fn seeds(&self) -> [Seed<'_>; 4] {
        [Seed::from(b"pool"), Seed::from(&self.mint_x), Seed::from(&self.mint_y), Seed::from(&self.bump)]
    }
}

/// Makes a new account at one of this program's own addresses, even if somebody already sent lamports there.
fn make(payer: &AccountInfo, account: &AccountInfo, space: usize, owner: &Pubkey, seeds: &[Seed]) -> ProgramResult {
    let lamports = Rent::get()?.minimum_balance(space);
    let signer = [Signer::from(seeds)];
    if account.lamports() == 0 {
        return CreateAccount { from: payer, to: account, lamports, space: space as u64, owner }.invoke_signed(&signer);
    }
    let missing = lamports.saturating_sub(account.lamports());
    if missing > 0 {
        Lamports { from: payer, to: account, lamports: missing }.invoke()?;
    }
    Allocate { account, space: space as u64 }.invoke_signed(&signer)?;
    Assign { account, owner }.invoke_signed(&signer)
}

/// payer (signs), pool, mint x, mint y, vault x, vault y, mint of the shares, token program, system program
fn create(program: &Pubkey, accounts: &[AccountInfo]) -> ProgramResult {
    let [payer, pool, mint_x, mint_y, vault_x, vault_y, shares, _token, _system] = accounts else { return Err(ProgramError::NotEnoughAccountKeys) };
    // One pool for a pair, so its mints have one order.
    need(mint_x.key() < mint_y.key(), Refused::Mints)?;
    for mint in [mint_x, mint_y] {
        need(Mint::from_account_info(mint).map_err(|_| Refused::Mints)?.is_initialized(), Refused::Mints)?;
    }
    let (pool_key, pool_bump) = find_program_address(&[b"pool", mint_x.key(), mint_y.key()], program);
    let (x_key, x_bump) = find_program_address(&[b"vault", &pool_key, mint_x.key()], program);
    let (y_key, y_bump) = find_program_address(&[b"vault", &pool_key, mint_y.key()], program);
    let (shares_key, shares_bump) = find_program_address(&[b"shares", &pool_key], program);
    need(pool.key() == &pool_key && vault_x.key() == &x_key && vault_y.key() == &y_key && shares.key() == &shares_key, Refused::Account)?;

    // An existing pool has an owner other than the system program, so making it again fails here.
    make(payer, pool, POOL_LEN, program, &[Seed::from(b"pool"), Seed::from(mint_x.key()), Seed::from(mint_y.key()), Seed::from(&[pool_bump])])?;
    for (vault, mint, bump) in [(vault_x, mint_x, x_bump), (vault_y, mint_y, y_bump)] {
        make(payer, vault, TokenAccount::LEN, &pinocchio_token::ID, &[Seed::from(b"vault"), Seed::from(&pool_key), Seed::from(mint.key()), Seed::from(&[bump])])?;
        InitializeAccount3 { account: vault, mint, owner: &pool_key }.invoke()?;
    }
    make(payer, shares, Mint::LEN, &pinocchio_token::ID, &[Seed::from(b"shares"), Seed::from(&pool_key), Seed::from(&[shares_bump])])?;
    InitializeMint2 { mint: shares, decimals: 6, mint_authority: &pool_key, freeze_authority: None }.invoke()?;

    let mut data = pool.try_borrow_mut_data()?;
    data[..8].copy_from_slice(MAGIC);
    data[8] = pool_bump;
    for (at, key) in [(MINT_X, mint_x.key()), (MINT_Y, mint_y.key()), (VAULT_X, &x_key), (VAULT_Y, &y_key), (SHARES, &shares_key)] {
        data[at..at + 32].copy_from_slice(key);
    }
    Ok(())
}

/// The accounts of `add` and `remove`: owner (signs), pool, vault x, vault y, mint of the shares, owner's x, owner's y, owner's shares, token program
fn both<'a>(program: &Pubkey, accounts: &'a [AccountInfo]) -> Result<(&'a [AccountInfo; 9], Pool, u64), ProgramError> {
    let accounts: &[AccountInfo; 9] = accounts.try_into().map_err(|_| ProgramError::NotEnoughAccountKeys)?;
    let pool = Pool::read(program, &accounts[1])?;
    need(accounts[2].key() == &pool.vault_x && accounts[3].key() == &pool.vault_y && accounts[4].key() == &pool.shares, Refused::Account)?;
    need(accounts[0].is_signer(), Refused::Account)?;
    let supply = Mint::from_account_info(&accounts[4])?.supply();
    Ok((accounts, pool, supply))
}

/// The named token accounts must be genuine SPL accounts of the intended
/// mint and owner. User accounts never alias a pool vault. Gifts to vaults
/// remain outside the recorded reserves.
fn balance(account: &AccountInfo, mint: &Pubkey, owner: &Pubkey) -> Result<u64, ProgramError> {
    let state = TokenAccount::from_account_info(account)?;
    need(state.mint() == mint && state.owner() == owner, Refused::Account)?;
    Ok(state.amount())
}

fn disjoint(pool: &Pool, users: &[&AccountInfo]) -> ProgramResult {
    for (i, user) in users.iter().enumerate() {
        need(user.key() != &pool.vault_x && user.key() != &pool.vault_y
            && user.key() != &pool.shares
            && users[..i].iter().all(|other| other.key() != user.key()), Refused::Account)?;
    }
    Ok(())
}

fn add(program: &Pubkey, accounts: &[AccountInfo], max_x: u64, max_y: u64, least: u64) -> ProgramResult {
    let ([owner, account, vault_x, vault_y, mint, from_x, from_y, to, _token], pool, supply) = both(program, accounts)?;
    let (x, y, shares) = math::add(max_x, max_y, pool.x, pool.y, supply).ok_or(Refused::Amount)?;
    need(shares >= least, Refused::Limit)?;
    disjoint(&pool, &[from_x, from_y, to])?;
    let vx = balance(vault_x, &pool.mint_x, account.key())?;
    let vy = balance(vault_y, &pool.mint_y, account.key())?;
    let ux = balance(from_x, &pool.mint_x, owner.key())?;
    let uy = balance(from_y, &pool.mint_y, owner.key())?;
    let us = balance(to, &pool.shares, owner.key())?;
    need(vx >= pool.x && vy >= pool.y, Refused::Account)?;
    Transfer { from: from_x, to: vault_x, authority: owner, amount: x }.invoke()?;
    Transfer { from: from_y, to: vault_y, authority: owner, amount: y }.invoke()?;
    MintTo { mint, account: to, mint_authority: account, amount: shares }.invoke_signed(&[Signer::from(&pool.seeds())])?;
    need(vx.checked_add(x) == Some(balance(vault_x, &pool.mint_x, account.key())?)
        && vy.checked_add(y) == Some(balance(vault_y, &pool.mint_y, account.key())?)
        && ux.checked_sub(x) == Some(balance(from_x, &pool.mint_x, owner.key())?)
        && uy.checked_sub(y) == Some(balance(from_y, &pool.mint_y, owner.key())?)
        && us.checked_add(shares) == Some(balance(to, &pool.shares, owner.key())?)
        && supply.checked_add(shares) == Some(Mint::from_account_info(mint)?.supply()), Refused::Account)?;
    pool.keep(account, pool.x + x, pool.y + y)
}

fn remove(program: &Pubkey, accounts: &[AccountInfo], shares: u64, least_x: u64, least_y: u64) -> ProgramResult {
    let ([owner, account, vault_x, vault_y, mint, to_x, to_y, from, _token], pool, supply) = both(program, accounts)?;
    let (x, y) = math::remove(shares, pool.x, pool.y, supply).ok_or(Refused::Amount)?;
    need(x >= least_x && y >= least_y, Refused::Limit)?;
    disjoint(&pool, &[to_x, to_y, from])?;
    let vx = balance(vault_x, &pool.mint_x, account.key())?;
    let vy = balance(vault_y, &pool.mint_y, account.key())?;
    let ux = balance(to_x, &pool.mint_x, owner.key())?;
    let uy = balance(to_y, &pool.mint_y, owner.key())?;
    let us = balance(from, &pool.shares, owner.key())?;
    need(vx >= pool.x && vy >= pool.y, Refused::Account)?;
    Burn { mint, account: from, authority: owner, amount: shares }.invoke()?;
    let seeds = pool.seeds();
    Transfer { from: vault_x, to: to_x, authority: account, amount: x }.invoke_signed(&[Signer::from(&seeds)])?;
    Transfer { from: vault_y, to: to_y, authority: account, amount: y }.invoke_signed(&[Signer::from(&seeds)])?;
    need(vx.checked_sub(x) == Some(balance(vault_x, &pool.mint_x, account.key())?)
        && vy.checked_sub(y) == Some(balance(vault_y, &pool.mint_y, account.key())?)
        && ux.checked_add(x) == Some(balance(to_x, &pool.mint_x, owner.key())?)
        && uy.checked_add(y) == Some(balance(to_y, &pool.mint_y, owner.key())?)
        && us.checked_sub(shares) == Some(balance(from, &pool.shares, owner.key())?)
        && supply.checked_sub(shares) == Some(Mint::from_account_info(mint)?.supply()), Refused::Account)?;
    pool.keep(account, pool.x - x, pool.y - y)
}

/// trader (signs), pool, vault that receives, vault that pays, trader's account that pays, trader's account that receives, token program.
/// The order of the two vaults is the direction.
fn swap(program: &Pubkey, accounts: &[AccountInfo], amount: u64, least: u64) -> ProgramResult {
    let [trader, account, vault_in, vault_out, from, to, _token] = accounts else { return Err(ProgramError::NotEnoughAccountKeys) };
    let pool = Pool::read(program, account)?;
    let x_to_y = vault_in.key() == &pool.vault_x && vault_out.key() == &pool.vault_y;
    need(x_to_y || (vault_in.key() == &pool.vault_y && vault_out.key() == &pool.vault_x), Refused::Account)?;
    let (reserve_in, reserve_out) = if x_to_y { (pool.x, pool.y) } else { (pool.y, pool.x) };
    let out = math::swap(amount, reserve_in, reserve_out).ok_or(Refused::Amount)?;
    need(out >= least, Refused::Limit)?;
    let (reserve_in, reserve_out) = (reserve_in + amount, reserve_out - out);
    let (x, y) = if x_to_y { (reserve_in, reserve_out) } else { (reserve_out, reserve_in) };
    need(trader.is_signer(), Refused::Account)?;
    disjoint(&pool, &[from, to])?;
    let (mint_in, mint_out) = if x_to_y { (&pool.mint_x, &pool.mint_y) } else { (&pool.mint_y, &pool.mint_x) };
    let vi = balance(vault_in, mint_in, account.key())?;
    let vo = balance(vault_out, mint_out, account.key())?;
    let ui = balance(from, mint_in, trader.key())?;
    let uo = balance(to, mint_out, trader.key())?;
    let (old_in, old_out) = if x_to_y { (pool.x, pool.y) } else { (pool.y, pool.x) };
    need(vi >= old_in && vo >= old_out, Refused::Account)?;
    Transfer { from, to: vault_in, authority: trader, amount }.invoke()?;
    Transfer { from: vault_out, to, authority: account, amount: out }.invoke_signed(&[Signer::from(&pool.seeds())])?;
    need(vi.checked_add(amount) == Some(balance(vault_in, mint_in, account.key())?)
        && vo.checked_sub(out) == Some(balance(vault_out, mint_out, account.key())?)
        && ui.checked_sub(amount) == Some(balance(from, mint_in, trader.key())?)
        && uo.checked_add(out) == Some(balance(to, mint_out, trader.key())?), Refused::Account)?;
    pool.keep(account, x, y)
}

/// owner (signs), mint, owner's token account, this program's address "test", token program.
/// Fills the account up to 1,000 tokens of 6 decimals. The mint must have given its authority to this program's address.
#[cfg(feature = "test-tokens")]
fn test_tokens(program: &Pubkey, accounts: &[AccountInfo]) -> ProgramResult {
    const FULL: u64 = 1_000_000_000;
    let [owner, mint, account, authority, _token] = accounts else { return Err(ProgramError::NotEnoughAccountKeys) };
    let (key, bump) = find_program_address(&[b"test"], program);
    need(owner.is_signer() && authority.key() == &key, Refused::Account)?;
    let there = {
        let state = TokenAccount::from_account_info(account)?;
        need(state.owner() == owner.key(), Refused::Account)?;
        state.amount()
    };
    let amount = FULL.checked_sub(there).filter(|amount| *amount > 0).ok_or(Refused::Enough)?;
    MintTo { mint, account, mint_authority: authority, amount }.invoke_signed(&[Signer::from(&[Seed::from(b"test"), Seed::from(&[bump])])])
}
