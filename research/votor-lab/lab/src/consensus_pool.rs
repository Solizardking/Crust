//! What one node knows from votes and certificates. The counters, the parent tracker and the vote
//! filter are Agave's files. Adding up a certificate follows `consensus_pool.rs` and `vote_pool.rs`.
#[allow(dead_code)]
#[path = "../agave/parent_ready_tracker.rs"]
pub mod parent_ready_tracker;
#[allow(dead_code)]
#[path = "../agave/slot_stake_counters.rs"]
mod slot_stake_counters;
#[allow(dead_code)]
#[path = "../agave/stats.rs"]
mod stats;

use {
    crate::{cluster_info::ClusterInfo, event::VotorEvent, first_votes::FirstVotes},
    agave_votor_messages::{
        certificate::CertificateType,
        consensus_message::Block,
        stake::{NonZeroStake, Stake},
        vote::Vote,
    },
    parent_ready_tracker::{BlockProductionParent, ParentReadyTracker},
    slot_stake_counters::SlotStakeCounters,
    solana_clock::Slot,
    std::{collections::BTreeMap, sync::Arc},
};

/// A certificate, with the numbers of the votes in it.
#[derive(Clone, Debug)]
pub struct Cert {
    pub kind: CertificateType,
    pub votes: Vec<usize>,
}

pub struct Pool {
    first: FirstVotes,
    /// For every vote content: who cast it, and the vote's number.
    tallies: Vec<(Vote, BTreeMap<usize, usize>)>,
    counters: BTreeMap<Slot, SlotStakeCounters>,
    pub tracker: ParentReadyTracker,
    pub certs: BTreeMap<CertificateType, Vec<usize>>,
    pub pending_safe_to_notar: Vec<Block>,
    pub highest_finalized: Option<Slot>,
    /// `highest_finalized_slot_cert`. It goes into the footer of our own blocks.
    pub footer: Vec<Cert>,
    pub root: Slot,
}

impl Pool {
    pub fn new(info: Arc<ClusterInfo>, root: Slot, ready: (Slot, Block)) -> Self {
        Self {
            first: FirstVotes::new(),
            tallies: vec![],
            counters: BTreeMap::new(),
            tracker: ParentReadyTracker::new(info, root, ready),
            certs: BTreeMap::new(),
            pending_safe_to_notar: vec![],
            highest_finalized: None,
            footer: vec![],
            root,
        }
    }

    pub fn accepts(&mut self, vote: Vote, from: usize, own: bool, validators: usize) -> bool {
        vote.slot() >= self.root && (own || self.first.accept(vote, from, validators))
    }

    fn tally(&self, vote: &Vote) -> BTreeMap<usize, usize> {
        self.tallies.iter().find(|t| t.0 == *vote).map(|t| t.1.clone()).unwrap_or_default()
    }

    /// `ConsensusPool::add_pool_vote`. Returns a certificate that this vote completes.
    pub fn add_vote(
        &mut self, vote: Vote, from: usize, number: usize, own: bool, stakes: &[u64], events: &mut Vec<VotorEvent>,
    ) -> Option<Cert> {
        let total = NonZeroStake::new(stakes.iter().sum()).expect("stake");
        let entry = match self.tallies.iter().position(|t| t.0 == vote) {
            Some(i) => i,
            None => {
                self.tallies.push((vote, BTreeMap::new()));
                self.tallies.len() - 1
            }
        };
        self.tallies[entry].1.insert(from, number);
        let stake = |t: &BTreeMap<usize, usize>| Stake(t.keys().map(|v| stakes[*v]).sum());
        let entry_stake = stake(&self.tallies[entry].1);
        let cert = self.complete(vote, &stake, total);
        let mut found = vec![];
        self.counters.entry(vote.slot()).or_insert_with(|| SlotStakeCounters::new(total)).add_vote(
            &vote, entry_stake, own, &mut found, &mut self.pending_safe_to_notar, &mut stats::ConsensusPoolStats::default(),
        );
        // Agave walks a hash map here. A fixed order makes a run repeatable.
        found.sort_by_key(|e| match e {
            VotorEvent::SafeToNotar(b) => (0, Some(*b)),
            _ => (1, None),
        });
        self.pending_safe_to_notar.sort();
        events.extend(found);
        if let Some(cert) = &cert {
            self.insert(cert, events);
        }
        cert
    }

    /// `VotePool::try_produce_cert`: which certificate, in which order of preference.
    fn complete(&self, vote: Vote, stake: &dyn Fn(&BTreeMap<usize, usize>) -> Stake, total: NonZeroStake) -> Option<Cert> {
        let build = |kind: CertificateType, votes: &[Vote]| {
            let mut all = BTreeMap::new();
            votes.iter().for_each(|v| all.extend(self.tally(v)));
            (total.fraction(stake(&all)) >= kind.threshold()).then(|| Cert { kind, votes: all.into_values().collect() })
        };
        let have = |kind: &CertificateType| self.certs.contains_key(kind);
        let (fast, notar, fallback) = match vote {
            Vote::Notarize(v) => (v.block, true, false),
            Vote::NotarizeFallback(v) => (v.block, false, true),
            _ => (Block { slot: 0, block_id: Default::default() }, false, false),
        };
        let kinds = [CertificateType::FinalizeFast(fast), CertificateType::Notarize(fast), CertificateType::NotarizeFallback(fast)];
        let both = [Vote::new_notarization_vote(fast), Vote::new_notarization_fallback_vote(fast)];
        if notar {
            for kind in &kinds[..2] {
                if have(kind) {
                    return None;
                }
                if let Some(cert) = build(*kind, &both[..1]) {
                    return Some(cert);
                }
            }
            if have(&kinds[2]) || self.tally(&both[1]).is_empty() {
                return None;
            }
            return build(kinds[2], &both);
        }
        if fallback {
            return if kinds.iter().any(have) { None } else { build(kinds[2], &both) };
        }
        let slot = vote.slot();
        match vote {
            Vote::Finalize(_) if !have(&CertificateType::Finalize(slot)) => build(CertificateType::Finalize(slot), &[vote]),
            Vote::Skip(_) | Vote::SkipFallback(_) if !have(&CertificateType::Skip(slot)) => {
                build(CertificateType::Skip(slot), &[Vote::new_skip_vote(slot), Vote::new_skip_fallback_vote(slot)])
            }
            _ => None,
        }
    }

    /// `ConsensusPool::insert_certificate`.
    pub fn insert(&mut self, cert: &Cert, events: &mut Vec<VotorEvent>) {
        self.certs.insert(cert.kind, cert.votes.clone());
        match cert.kind {
            CertificateType::NotarizeFallback(b) => {
                events.push(VotorEvent::BlockNotarFallback(b));
                self.tracker.add_new_notar_fallback_or_stronger(b, events);
            }
            CertificateType::Skip(slot) => self.tracker.add_new_skip(slot, events),
            CertificateType::Notarize(b) => {
                events.push(VotorEvent::BlockNotarized(b));
                self.tracker.add_new_notar_fallback_or_stronger(b, events);
                if self.certs.contains_key(&CertificateType::Finalize(b.slot)) {
                    self.finalized(b, false, events);
                }
            }
            CertificateType::Finalize(slot) => {
                let block = self.certs.keys().find_map(|k| match k {
                    CertificateType::Notarize(b) if b.slot == slot => Some(*b),
                    _ => None,
                });
                if let Some(b) = block {
                    self.finalized(b, false, events);
                }
            }
            CertificateType::FinalizeFast(b) => {
                self.finalized(b, true, events);
                self.tracker.add_new_notar_fallback_or_stronger(b, events);
            }
            CertificateType::Genesis(_) => unreachable!("the lab starts after the migration"),
        }
    }

    fn finalized(&mut self, block: Block, fast: bool, events: &mut Vec<VotorEvent>) {
        events.push(VotorEvent::Finalized(block, fast));
        if Some(block.slot) > self.highest_finalized {
            self.highest_finalized = Some(block.slot);
            let kinds = if fast {
                vec![CertificateType::FinalizeFast(block)]
            } else {
                vec![CertificateType::Notarize(block), CertificateType::Finalize(block.slot)]
            };
            self.footer = kinds.into_iter().map(|kind| Cert { kind, votes: self.certs[&kind].clone() }).collect();
        }
    }

    pub fn certified(&self, block: Block) -> bool {
        self.tracker.has_notar_fallback_or_stronger(block)
    }

    /// The parent for our own window, if there still is one to build on.
    pub fn parent_for(&self, slot: Slot) -> Option<Block> {
        match self.tracker.block_production_parent(slot) {
            BlockProductionParent::Parent(b) => Some(b),
            _ => None,
        }
    }

    /// `ConsensusPool::maybe_prune`.
    pub fn prune(&mut self, root: Slot) {
        if root <= self.root {
            return;
        }
        self.certs.retain(|k, _| k.slot() >= root);
        self.tallies.retain(|t| t.0.slot() >= root);
        self.counters = self.counters.split_off(&root);
        self.tracker.set_root(root);
        self.pending_safe_to_notar.retain(|b| b.slot >= root);
        self.root = root;
    }
}
