//! Agave drops a validator's conflicting votes before the pool sees them.
#[allow(dead_code)]
#[path = "../agave/first_vote_filter.rs"]
mod filter;
use solana_bls_signatures::Signature;
use agave_votor_messages::{unverified_vote_message::UnverifiedVoteMessage, vote::Vote};

pub struct FirstVotes(filter::VotePool);

impl FirstVotes {
    pub fn new() -> Self {
        Self(filter::VotePool::default())
    }
    /// The filter reads the vote and the rank. The signature field is all zeros and nobody checks it.
    pub fn accept(&mut self, vote: Vote, rank: usize, validators: usize) -> bool {
        let msg = UnverifiedVoteMessage { vote, signature: Signature([0; 192]), shred_version: 0 };
        self.0.try_add_vote(&msg, rank as u16, validators).is_ok()
    }
}
