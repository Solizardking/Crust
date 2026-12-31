//! The part of Agave's `VotorEvent` that the lab uses, with the same names.
use {agave_votor_messages::consensus_message::Block, solana_clock::Slot};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VotorEvent {
    /// The block is replayed. Agave carries the bank here.
    Block(Block),
    BlockNotarized(Block),
    BlockNotarFallback(Block),
    FirstShred(Slot),
    ParentReady { slot: Slot, parent_block: Block },
    TimeoutCrashedLeader(Slot),
    Timeout(Slot),
    SafeToNotar(Block),
    SafeToSkip(Slot),
    Finalized(Block, bool),
    Standstill(Slot),
}

impl VotorEvent {
    /// As in Agave: events at or below the root are old.
    pub fn should_ignore(&self, root: Slot) -> bool {
        match *self {
            Self::FirstShred(s) | Self::TimeoutCrashedLeader(s) | Self::Timeout(s) | Self::SafeToSkip(s) => s <= root,
            Self::Block(b) | Self::BlockNotarized(b) | Self::BlockNotarFallback(b) | Self::SafeToNotar(b)
            | Self::Finalized(b, _) => b.slot <= root,
            Self::ParentReady { slot, .. } => slot <= root,
            Self::Standstill(s) => s < root,
        }
    }
}
