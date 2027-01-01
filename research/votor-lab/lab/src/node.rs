//! One node. Every function names the function of Agave's `event_handler.rs` that it retells.
use {
    crate::{
        cluster_info::ClusterInfo,
        consensus_pool::{Cert, Pool},
        event::VotorEvent,
        vote_history::{VoteHistory, VoteHistoryVersions},
        world::{Out, Shared},
    },
    agave_votor_messages::{consensus_message::Block, vote::Vote},
    solana_clock::Slot,
    solana_leader_schedule::NUM_CONSECUTIVE_LEADER_SLOTS,
    solana_pubkey::Pubkey,
    std::{
        collections::{BTreeMap, BTreeSet, HashSet, VecDeque},
        sync::Arc,
    },
};

pub fn window() -> Slot {
    NUM_CONSECUTIVE_LEADER_SLOTS.get() as Slot
}
pub fn window_start(slot: Slot) -> Slot {
    slot - slot % window()
}
pub fn window_end(slot: Slot) -> Slot {
    window_start(slot) + window() - 1
}

pub struct Node {
    pub id: usize,
    key: Pubkey,
    /// A faulty node. It follows the others, and signs whatever does harm.
    pub evil: bool,
    pub history: VoteHistory,
    /// The history as last written. A restart begins from these bytes.
    pub saved: Vec<u8>,
    pub pool: Pool,
    /// Blocks received, and blocks replayed. Both survive a restart, as a ledger does.
    pub have: BTreeSet<usize>,
    pub replayed: BTreeSet<usize>,
    pending_blocks: BTreeMap<Slot, Vec<usize>>,
    finalized_blocks: BTreeSet<Block>,
    /// For the report: every block this node ever saw final, and whether by the fast path.
    pub final_log: BTreeMap<usize, (bool, u64)>,
    received_shred: BTreeSet<Slot>,
    timers: HashSet<Slot>,
    standstill_slot: Option<Slot>,
    standstill_timer: u64,
    highest_parent_ready: Slot,
    /// A window of our own that waits for its parent to be replayed.
    produce: Option<(Slot, Block)>,
    pending_safe_to_notar: BTreeSet<Block>,
    events: VecDeque<VotorEvent>,
    own: VecDeque<usize>,
}

impl Node {
    pub fn new(id: usize, evil: bool, genesis: Block, saved: Option<&[u8]>, now: u64) -> Self {
        let key = Pubkey::new_from_array([id as u8 + 1; 32]);
        let mut history = match saved {
            Some(bytes) => {
                let VoteHistoryVersions::Current(h) = wincode::deserialize(bytes).expect("saved history");
                h
            }
            None => VoteHistory::new(key, 0),
        };
        history.initialize_genesis(genesis);
        // `ConsensusPoolContext::_initial_parent_ready`. The root block is the genesis block or a block of ours.
        let root = history.root();
        let root_block = if root == 0 { genesis } else {
            Block { slot: root, block_id: history.voted_notar(root).unwrap_or_default() }
        };
        let mut ready = (root_block.slot + 1, root_block);
        if let Some(restored) = history.highest_parent_ready() && restored.0 > ready.0 {
            ready = restored;
        }
        let saved = wincode::serialize(&VoteHistoryVersions::Current(history.clone())).expect("history");
        Self {
            id, key, evil, saved,
            pool: Pool::new(Arc::new(ClusterInfo(key)), root, ready),
            history,
            have: BTreeSet::from([0]),
            replayed: BTreeSet::from([0]),
            pending_blocks: BTreeMap::new(),
            finalized_blocks: BTreeSet::new(),
            final_log: BTreeMap::new(),
            received_shred: BTreeSet::new(),
            timers: HashSet::new(),
            standstill_slot: None,
            standstill_timer: now,
            highest_parent_ready: root,
            produce: None,
            pending_safe_to_notar: BTreeSet::new(),
            events: VecDeque::from([VotorEvent::ParentReady { slot: ready.0, parent_block: ready.1 }]),
            own: VecDeque::new(),
        }
    }

    /// After a restart: replay the ledger, count our own votes again.
    pub fn resume(&mut self, sh: &mut Shared, have: BTreeSet<usize>, replayed: BTreeSet<usize>) {
        self.have = have;
        self.replayed = replayed;
        let root = self.history.root();
        let mut votes = self.history.votes_cast_since(root.saturating_sub(1));
        votes.sort_by_key(|v| sh.number(self.id, v));
        self.own.extend(votes.iter().map(|v| sh.number(self.id, v)));
        for &b in &self.replayed {
            if sh.blocks[b].slot > root {
                self.events.push_back(VotorEvent::Block(sh.blocks[b].block()));
            }
        }
        self.drain(sh);
    }

    pub fn on_vote(&mut self, sh: &mut Shared, number: usize) {
        self.ingest(sh, number, false);
        self.drain(sh);
    }

    fn ingest(&mut self, sh: &mut Shared, number: usize, own: bool) {
        let (from, vote) = sh.votes[number];
        if from == self.id && !own || !self.pool.accepts(vote, from, own, sh.nodes) {
            return;
        }
        sh.trace.push(format!("r {} {number}", self.id));
        let mut found = vec![];
        let stakes = sh.stakes(vote.slot()).to_vec();
        let cert = self.pool.add_vote(vote, from, number, own, &stakes, &mut found);
        self.take(sh, found);
        if let Some(cert) = cert {
            sh.out.push((self.id, Out::Cert(cert)));
        }
    }

    pub fn on_cert(&mut self, sh: &mut Shared, cert: &Cert) {
        if cert.kind.slot() < self.pool.root || self.pool.certs.contains_key(&cert.kind) {
            return;
        }
        for v in &cert.votes {
            sh.trace.push(format!("c {} {v}", self.id));
        }
        let mut found = vec![];
        self.pool.insert(cert, &mut found);
        self.take(sh, found);
        self.drain(sh);
    }

    /// New events from the pool. A finalized block restarts the standstill timer.
    fn take(&mut self, sh: &Shared, found: Vec<VotorEvent>) {
        if found.iter().any(|e| matches!(e, VotorEvent::Finalized(..))) {
            self.standstill_timer = sh.now;
        }
        self.events.extend(found);
    }

    pub fn on_block(&mut self, sh: &mut Shared, b: usize) {
        if !self.have.insert(b) {
            return;
        }
        self.events.push_back(VotorEvent::FirstShred(sh.blocks[b].slot));
        self.replay(sh);
        self.drain(sh);
    }

    /// Replay every block whose parent is replayed. Ask for a missing parent.
    fn replay(&mut self, sh: &mut Shared) {
        loop {
            let next = self.have.iter().copied()
                .find(|b| !self.replayed.contains(b) && self.replayed.contains(&sh.blocks[*b].parent));
            let Some(b) = next else { break };
            self.replayed.insert(b);
            self.events.push_back(VotorEvent::Block(sh.blocks[b].block()));
            // `BlockComponentProcessor`: replay gives the certificates in the footer to the pool.
            for cert in sh.blocks[b].footer.clone() {
                self.on_cert(sh, &cert);
            }
        }
        for b in &self.have {
            let parent = sh.blocks[*b].parent;
            if !self.have.contains(&parent) {
                sh.out.push((self.id, Out::Repair(parent)));
            }
        }
    }

    pub fn on_event(&mut self, sh: &mut Shared, event: VotorEvent) {
        self.events.push_back(event);
        self.drain(sh);
    }

    /// The standstill check of `ConsensusPoolService::main_loop`: 10 seconds without a finalized block.
    pub fn on_tick(&mut self, sh: &mut Shared) {
        if sh.now - self.standstill_timer > 10_000 {
            self.standstill_timer = sh.now;
            let highest = self.pool.highest_finalized.unwrap_or(self.history.root());
            self.events.push_back(VotorEvent::Standstill(highest));
            // `get_certs_for_standstill`
            for (kind, votes) in self.pool.certs.iter().filter(|(k, _)| k.slot() > highest) {
                sh.out.push((self.id, Out::Cert(Cert { kind: *kind, votes: votes.clone() })));
            }
        }
        self.drain(sh);
    }

    fn drain(&mut self, sh: &mut Shared) {
        loop {
            self.process_pending_safe_to_notar(sh);
            self.start_window(sh);
            if let Some(number) = self.own.pop_front() {
                self.ingest(sh, number, !self.evil);
            } else if let Some(event) = self.events.pop_front() {
                if !event.should_ignore(self.history.root()) {
                    if self.evil { self.handle_evil(sh, event) } else { self.handle(sh, event) }
                }
            } else {
                break;
            }
        }
    }

    /// `ConsensusPoolService::process_pending_safe_to_notar`
    fn process_pending_safe_to_notar(&mut self, sh: &mut Shared) {
        for b in std::mem::take(&mut self.pool.pending_safe_to_notar) {
            if self.pending_safe_to_notar.insert(b) && !self.have.contains(&sh.index(&b)) {
                sh.out.push((self.id, Out::Repair(sh.index(&b))));
            }
        }
        let highest = self.pool.highest_finalized.unwrap_or(0);
        for b in self.pending_safe_to_notar.clone() {
            let i = sh.index(&b);
            if b.slot <= highest {
                self.pending_safe_to_notar.remove(&b);
            } else if self.have.contains(&i) && self.pool.certified(sh.blocks[sh.blocks[i].parent].block()) {
                self.pending_safe_to_notar.remove(&b);
                self.events.push_back(VotorEvent::SafeToNotar(b));
            }
        }
    }

    /// `add_produce_block_event`, then wait until the parent is replayed.
    fn start_window(&mut self, sh: &mut Shared) {
        if let Some((slot, parent)) = self.produce && self.replayed.contains(&sh.index(&parent)) {
            self.produce = None;
            sh.out.push((self.id, Out::Produce(slot, sh.index(&parent))));
        }
    }

    fn cast(&mut self, sh: &mut Shared, vote: Vote) {
        self.history.add_vote(vote);
        self.saved = wincode::serialize(&VoteHistoryVersions::Current(self.history.clone())).expect("history");
        let number = sh.sign(self.id, vote);
        self.own.push_back(number);
        sh.out.push((self.id, Out::Vote(number, None)));
    }

    fn parent_ready(&mut self, sh: &mut Shared, slot: Slot, parent: Block) {
        // handle_parent_ready_event
        self.history.add_parent_ready(slot, parent);
        self.check_pending_blocks(sh);
        if self.timers.insert(slot) {
            sh.out.push((self.id, Out::Timers(slot, self.standstill_slot)));
        }
        self.repair(sh, parent);
        if slot > self.highest_parent_ready {
            self.highest_parent_ready = slot;
            if sh.leader(slot) == self.id && let Some(p) = self.pool.parent_for(slot) {
                self.produce = Some((slot, p));
            }
        }
    }

    fn repair(&self, sh: &mut Shared, b: Block) {
        let i = sh.index(&b);
        if !self.have.contains(&i) {
            sh.out.push((self.id, Out::Repair(i)));
        }
    }

    fn handle(&mut self, sh: &mut Shared, event: VotorEvent) {
        match event {
            VotorEvent::Block(b) => {
                let i = sh.index(&b);
                if self.try_notar(sh, i) {
                    self.check_pending_blocks(sh);
                } else if !self.history.voted(b.slot) {
                    self.pending_blocks.entry(b.slot).or_default().push(i);
                }
                self.set_root(sh);
                self.add_missing_parent_ready(sh, b);
            }
            VotorEvent::BlockNotarized(b) => {
                self.history.add_block_notarized(b);
                self.try_final(sh, b);
                self.repair(sh, b);
            }
            VotorEvent::BlockNotarFallback(b) => self.repair(sh, b),
            VotorEvent::FirstShred(slot) => {
                self.received_shred.insert(slot);
            }
            VotorEvent::ParentReady { slot, parent_block } => self.parent_ready(sh, slot, parent_block),
            VotorEvent::TimeoutCrashedLeader(slot) => {
                if !self.history.voted(slot) && !self.received_shred.contains(&slot) {
                    self.try_skip_window(sh, slot);
                }
            }
            VotorEvent::Timeout(slot) => {
                if !self.history.voted(slot) {
                    self.try_skip_window(sh, slot);
                }
            }
            VotorEvent::SafeToNotar(b) => {
                self.try_skip_window(sh, b.slot);
                if !self.history.its_over(b.slot) && !self.history.voted_notar_fallback(b.slot, b.block_id) {
                    self.cast(sh, Vote::new_notarization_fallback_vote(b));
                }
            }
            VotorEvent::SafeToSkip(slot) => {
                self.try_skip_window(sh, slot);
                if !self.history.its_over(slot) && !self.history.voted_skip_fallback(slot) {
                    self.cast(sh, Vote::new_skip_fallback_vote(slot));
                }
            }
            VotorEvent::Finalized(b, fast) => {
                self.finalized(sh, b, fast);
                self.set_root(sh);
                if self.standstill_slot.is_some_and(|s| b.slot > s) {
                    self.standstill_slot = None;
                }
                self.add_missing_parent_ready(sh, b);
            }
            VotorEvent::Standstill(highest) => {
                self.standstill_slot.get_or_insert(highest);
                // refresh_votes. Agave walks a hash map here; the vote's number gives a fixed order.
                let mut votes = self.history.votes_cast_since(highest);
                votes.sort_by_key(|v| sh.number(self.id, v));
                for v in votes {
                    sh.out.push((self.id, Out::Vote(sh.number(self.id, &v), None)));
                }
            }
        }
    }

    fn finalized(&mut self, sh: &mut Shared, b: Block, fast: bool) {
        self.finalized_blocks.insert(b);
        let entry = self.final_log.entry(sh.index(&b)).or_insert((fast, sh.now));
        entry.0 |= fast;
        self.repair(sh, b);
    }

    fn check_pending_blocks(&mut self, sh: &mut Shared) {
        let blocks: Vec<usize> = self.pending_blocks.values().flatten().copied().collect();
        for b in blocks {
            self.try_notar(sh, b);
        }
    }

    fn try_notar(&mut self, sh: &mut Shared, i: usize) -> bool {
        let (b, parent) = (sh.blocks[i].block(), sh.blocks[sh.blocks[i].parent].block());
        // A pending block can fall behind the root. Agave drops it when it sets the root.
        if self.history.voted(b.slot) {
            return false;
        }
        if b.slot % window() == 0 || b.slot == 1 {
            if !self.history.is_parent_ready(b.slot, &parent) {
                return false;
            }
        } else if parent.slot + 1 != b.slot || parent.slot < self.history.root()
            || self.history.voted_notar(parent.slot) != Some(parent.block_id) {
            return false;
        }
        self.cast(sh, Vote::new_notarization_vote(b));
        self.pending_blocks.remove(&b.slot);
        self.try_final(sh, b);
        true
    }

    fn try_final(&mut self, sh: &mut Shared, b: Block) {
        let h = &self.history;
        if h.is_block_notarized(&b) && !h.its_over(b.slot) && !h.bad_window(b.slot)
            && h.voted_notar(b.slot) == Some(b.block_id) {
            self.cast(sh, Vote::new_finalization_vote(b.slot));
        }
    }

    fn try_skip_window(&mut self, sh: &mut Shared, slot: Slot) {
        for s in window_start(slot).max(self.history.root())..=window_end(slot) {
            if !self.history.voted(s) {
                self.cast(sh, Vote::new_skip_vote(s));
                self.pending_blocks.remove(&s);
            }
        }
    }

    fn add_missing_parent_ready(&mut self, sh: &mut Shared, b: Block) {
        let first = window_start(b.slot);
        let i = sh.index(&b);
        if first == 0 || self.history.highest_parent_ready_slot() >= Some(first)
            || !self.finalized_blocks.contains(&b) || !self.replayed.contains(&i) {
            return;
        }
        let parent = sh.blocks[sh.blocks[i].parent].block();
        self.parent_ready(sh, b.slot, parent);
    }

    /// `check_rootable_blocks_and_bank_hash_mismatches`, `set_root` and the pool's prune.
    fn set_root(&mut self, sh: &Shared) {
        let old = self.history.root();
        let new = self.finalized_blocks.iter().rev()
            .find(|b| b.slot > old && self.history.voted(b.slot) && self.replayed.contains(&sh.index(b))).copied();
        if let Some(b) = new {
            self.history.set_root(b.slot);
            self.pending_blocks = self.pending_blocks.split_off(&b.slot);
            self.finalized_blocks.retain(|f| f.slot >= b.slot);
            self.received_shred = self.received_shred.split_off(&b.slot);
            self.pool.prune(b.slot);
        }
    }

    /// A faulty node signs both ways: every block of a slot, skip, both fallbacks and finalize, each
    /// to a different half of the others.
    fn handle_evil(&mut self, sh: &mut Shared, event: VotorEvent) {
        match event {
            VotorEvent::Block(b) => {
                for vote in [
                    Vote::new_notarization_vote(b),
                    Vote::new_skip_vote(b.slot),
                    Vote::new_finalization_vote(b.slot),
                    Vote::new_notarization_fallback_vote(b),
                    Vote::new_skip_fallback_vote(b.slot),
                ] {
                    let half = sh.rng.next() | 1 << 63;
                    let number = sh.sign(self.id, vote);
                    sh.out.push((self.id, Out::Vote(number, Some(half))));
                }
            }
            VotorEvent::ParentReady { slot, parent_block } => {
                self.repair(sh, parent_block);
                if slot > self.highest_parent_ready {
                    self.highest_parent_ready = slot;
                    if sh.leader(slot) == self.id && let Some(p) = self.pool.parent_for(slot) {
                        self.produce = Some((slot, p));
                    }
                }
            }
            VotorEvent::BlockNotarized(b) | VotorEvent::BlockNotarFallback(b) | VotorEvent::Finalized(b, _) => self.repair(sh, b),
            _ => {}
        }
    }

    pub fn key(&self) -> Pubkey {
        self.key
    }
}
