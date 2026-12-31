//! The made-up network: time, loss, delay, repeats, partitions, crashes. Same input, same run.
use {
    crate::{
        consensus_pool::Cert,
        event::VotorEvent,
        node::{Node, window, window_end},
    },
    agave_votor_messages::{certificate::CertificateType, consensus_message::Block, vote::Vote},
    serde_json::{Value, json},
    solana_clock::Slot,
    std::{
        cmp::Reverse,
        collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap},
    },
};

/// SplitMix64.
pub struct Rng(u64);
impl Rng {
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^ (z >> 31)
    }
    fn between(&mut self, lo: u64, hi: u64) -> u64 {
        lo + self.next() % (hi - lo + 1)
    }
    fn percent(&mut self, p: u64) -> bool {
        self.next() % 100 < p
    }
}

pub struct BlockInfo {
    pub slot: Slot,
    pub parent: usize,
    id: agave_votor_messages::consensus_message::BlockId,
    made: u64,
    /// The newest finalization that the leader knew of.
    pub footer: Vec<Cert>,
}
impl BlockInfo {
    pub fn block(&self) -> Block {
        Block { slot: self.slot, block_id: self.id }
    }
}

/// What a node asks of the world.
pub enum Out {
    /// Send this vote. A mask picks the receivers of a faulty node's vote.
    Vote(usize, Option<u64>),
    Cert(Cert),
    Repair(usize),
    Produce(Slot, usize),
    Timers(Slot, Option<Slot>),
}

/// What all nodes share: the list of votes, the blocks, the trace.
pub struct Shared {
    pub now: u64,
    pub nodes: usize,
    pub votes: Vec<(usize, Vote)>,
    numbers: HashMap<(usize, Vote), usize>,
    pub blocks: Vec<BlockInfo>,
    index: HashMap<Block, usize>,
    pub trace: Vec<String>,
    pub out: Vec<(usize, Out)>,
    pub rng: Rng,
    tables: Vec<Vec<u64>>,
}

impl Shared {
    pub fn stakes(&self, slot: Slot) -> &[u64] {
        &self.tables[((slot / window()) as usize).min(self.tables.len() - 1)]
    }
    pub fn leader(&self, slot: Slot) -> usize {
        (slot / window()) as usize % self.nodes
    }
    pub fn index(&self, b: &Block) -> usize {
        self.index[b]
    }
    pub fn number(&self, node: usize, vote: &Vote) -> usize {
        self.numbers[&(node, *vote)]
    }
    /// Records the vote. This is the moment at which a real node would sign.
    pub fn sign(&mut self, node: usize, vote: Vote) -> usize {
        if let Some(n) = self.numbers.get(&(node, vote)) {
            return *n;
        }
        self.trace.push(match vote {
            Vote::Notarize(v) => format!("n {node} {}", self.index(&v.block)),
            Vote::Skip(v) => format!("s {node} {}", v.slot),
            Vote::NotarizeFallback(v) => format!("N {node} {}", self.index(&v.block)),
            Vote::SkipFallback(v) => format!("S {node} {}", v.slot),
            Vote::Finalize(v) => format!("F {node} {}", v.slot),
            Vote::Genesis(_) => unreachable!(),
        });
        self.votes.push((node, vote));
        self.numbers.insert((node, vote), self.votes.len() - 1);
        self.votes.len() - 1
    }
    fn add_block(&mut self, slot: Slot, parent: usize, footer: Vec<Cert>) -> usize {
        let n = self.blocks.len();
        let id = solana_sha256_hasher::hashv(&[b"crust votor lab block", &(n as u64).to_le_bytes()]).into();
        self.blocks.push(BlockInfo { slot, parent, id, made: self.now, footer });
        self.index.insert(self.blocks[n].block(), n);
        n
    }
}

enum Act {
    Vote(usize, usize),
    Cert(usize, Cert),
    Block(usize, usize),
    Shred(usize, Slot),
    /// Node, its start count, event.
    Timer(usize, u32, VotorEvent),
    Tick(usize),
    Repair(usize, u32, usize),
    /// Leader, its start count, slot, end of window, parents (two chains for a faulty leader).
    Make(usize, u32, Slot, Vec<usize>),
    Crash(usize),
    Start(usize, bool),
}

pub struct World {
    sh: Shared,
    nodes: Vec<Node>,
    up: Vec<bool>,
    starts: Vec<u32>,
    queue: BinaryHeap<Reverse<(u64, u64)>>,
    acts: HashMap<u64, Act>,
    seq: u64,
    until: u64,
    delay: (u64, u64),
    loss: u64,
    repeat: u64,
    /// Percent of block deliveries that come very late, and how late.
    late: (u64, u64),
    partitions: Vec<(u64, u64, Vec<usize>)>,
    faulty: Vec<usize>,
    silent: Vec<usize>,
    skips: BTreeSet<Slot>,
}

const SLOT_MS: u64 = 400;
const DELTA_TIMEOUT_MS: u64 = crate::common::DELTA_TIMEOUT.as_millis() as u64;

fn list(v: &Value) -> Vec<usize> {
    v.as_array().map(|a| a.iter().map(|x| x.as_u64().unwrap() as usize).collect()).unwrap_or_default()
}

impl World {
    pub fn new(sc: &Value) -> Self {
        let num = |k: &str, d: u64| sc.get(k).map_or(d, |v| v.as_u64().expect(k));
        let tables: Vec<Vec<u64>> = sc["stakes"].as_array().expect("stakes").iter()
            .map(|t| t.as_array().unwrap().iter().map(|x| x.as_u64().unwrap()).collect()).collect();
        let nodes = tables[0].len();
        assert!(tables.iter().all(|t| t.len() == nodes) && nodes <= 60);
        let mut sh = Shared {
            now: 0, nodes, votes: vec![], numbers: HashMap::new(), blocks: vec![], index: HashMap::new(),
            trace: vec![], out: vec![], rng: Rng(num("seed", 1)), tables,
        };
        sh.add_block(0, 0, vec![]);
        let genesis = sh.blocks[0].block();
        let faulty = list(&sc["faulty"]);
        let mut w = Self {
            nodes: (0..nodes).map(|i| Node::new(i, faulty.contains(&i), genesis, None, 0)).collect(),
            up: vec![true; nodes],
            starts: vec![0; nodes],
            queue: BinaryHeap::new(), acts: HashMap::new(), seq: 0,
            until: num("until_ms", 20_000),
            delay: (num("delay_min_ms", 20), num("delay_max_ms", 80)),
            loss: num("loss_percent", 0),
            repeat: num("repeat_percent", 0),
            late: (num("late_block_percent", 0), num("late_block_ms", 0)),
            partitions: vec![],
            silent: list(&sc["silent_leaders"]),
            faulty, sh, skips: BTreeSet::new(),
        };
        for p in sc["partitions"].as_array().into_iter().flatten() {
            w.partitions.push((p["from_ms"].as_u64().unwrap(), p["to_ms"].as_u64().unwrap(), list(&p["side"])));
        }
        for d in sc["down"].as_array().into_iter().flatten() {
            let node = d["node"].as_u64().unwrap() as usize;
            w.at(d["from_ms"].as_u64().unwrap(), Act::Crash(node));
            if let Some(t) = d["to_ms"].as_u64() {
                w.at(t, Act::Start(node, d["lose_history"] == json!(true)));
            }
        }
        for i in 0..nodes {
            w.at(1000 + i as u64, Act::Tick(i));
        }
        w
    }

    fn at(&mut self, time: u64, act: Act) {
        self.seq += 1;
        self.queue.push(Reverse((time, self.seq)));
        self.acts.insert(self.seq, act);
    }

    fn cut(&self, a: usize, b: usize) -> bool {
        self.partitions.iter().any(|(from, to, side)| {
            (*from..*to).contains(&self.sh.now) && side.contains(&a) != side.contains(&b)
        })
    }

    /// The times at which a message arrives: none if lost, two if repeated.
    fn arrivals(&mut self, from: usize, to: usize) -> Vec<u64> {
        if self.cut(from, to) || self.sh.rng.percent(self.loss) {
            return vec![];
        }
        let n = 1 + self.sh.rng.percent(self.repeat) as usize;
        (0..n).map(|_| self.sh.now + self.sh.rng.between(self.delay.0, self.delay.1)).collect()
    }

    pub fn run(&mut self) {
        for i in 0..self.nodes.len() {
            if self.up[i] {
                self.nodes[i].on_tick(&mut self.sh);
            }
        }
        self.flush();
        while let Some(Reverse((time, seq))) = self.queue.pop() {
            if time > self.until {
                break;
            }
            self.sh.now = time;
            let act = self.acts.remove(&seq).unwrap();
            self.act(act);
            self.flush();
        }
    }

    fn act(&mut self, act: Act) {
        let sh = &mut self.sh;
        match act {
            Act::Vote(to, n) if self.up[to] => self.nodes[to].on_vote(sh, n),
            Act::Cert(to, c) if self.up[to] => self.nodes[to].on_cert(sh, &c),
            Act::Block(to, b) if self.up[to] => self.nodes[to].on_block(sh, b),
            Act::Shred(to, s) if self.up[to] => self.nodes[to].on_event(sh, VotorEvent::FirstShred(s)),
            Act::Timer(to, start, e) if self.up[to] && self.starts[to] == start => self.nodes[to].on_event(sh, e),
            Act::Tick(i) => {
                if self.up[i] {
                    self.nodes[i].on_tick(sh);
                }
                self.at(self.sh.now + 1000, Act::Tick(i));
            }
            Act::Repair(i, start, b) if self.starts[i] == start && !self.nodes[i].have.contains(&b) => {
                let source = (0..self.nodes.len()).any(|j| j != i && self.up[j] && self.nodes[j].have.contains(&b) && !self.cut(i, j));
                if source {
                    let t = self.sh.now + 2 * self.sh.rng.between(self.delay.0, self.delay.1);
                    self.at(t, Act::Block(i, b));
                }
                self.at(self.sh.now + 2000, Act::Repair(i, start, b));
            }
            Act::Make(leader, start, slot, parents) if self.up[leader] && self.starts[leader] == start => {
                self.make(leader, start, slot, parents)
            }
            Act::Crash(i) => self.up[i] = false,
            Act::Start(i, lose) => {
                let old = &self.nodes[i];
                let saved = (!lose).then(|| old.saved.clone());
                let (have, replayed, log) = (old.have.clone(), old.replayed.clone(), old.final_log.clone());
                let genesis = self.sh.blocks[0].block();
                self.up[i] = true;
                self.starts[i] += 1;
                self.sh.trace.push(format!("x {i}"));
                self.nodes[i] = Node::new(i, self.faulty.contains(&i), genesis, saved.as_deref(), self.sh.now);
                self.nodes[i].final_log = log;
                self.nodes[i].resume(&mut self.sh, have, replayed);
            }
            _ => {}
        }
    }

    /// The leader finishes one slot. A faulty leader keeps two chains and shows each to one half.
    fn make(&mut self, leader: usize, start: u32, slot: Slot, parents: Vec<usize>) {
        let mut made = vec![];
        for (chain, parent) in parents.iter().enumerate() {
            let b = self.sh.add_block(slot, *parent, self.nodes[leader].pool.footer.clone());
            made.push(b);
            for to in 0..self.nodes.len() {
                if to == leader || parents.len() > 1 && to % 2 != chain {
                    continue;
                }
                for mut t in self.arrivals(leader, to) {
                    if self.sh.rng.percent(self.late.0) {
                        t += self.late.1;
                    } else if self.up[to] {
                        // The first piece of the block came one slot time earlier.
                        self.at(self.sh.now, Act::Shred(to, slot));
                    }
                    self.at(t, Act::Block(to, b));
                }
            }
            self.nodes[leader].on_block(&mut self.sh, b);
        }
        if slot < window_end(slot) {
            self.at(self.sh.now + SLOT_MS, Act::Make(leader, start, slot + 1, made));
        }
    }

    fn flush(&mut self) {
        while !self.sh.out.is_empty() {
            for (from, out) in std::mem::take(&mut self.sh.out) {
                match out {
                    Out::Vote(n, mask) => {
                        for to in (0..self.nodes.len()).filter(|t| *t != from && mask.is_none_or(|m| m >> t & 1 == 1)) {
                            for t in self.arrivals(from, to) {
                                self.at(t, Act::Vote(to, n));
                            }
                        }
                    }
                    Out::Cert(cert) => {
                        if let CertificateType::Skip(s) = cert.kind {
                            self.skips.insert(s);
                        }
                        for to in (0..self.nodes.len()).filter(|t| *t != from) {
                            for t in self.arrivals(from, to) {
                                self.at(t, Act::Cert(to, cert.clone()));
                            }
                        }
                    }
                    Out::Repair(b) => self.at(self.sh.now, Act::Repair(from, self.starts[from], b)),
                    Out::Produce(slot, parent) => {
                        if !self.silent.contains(&from) {
                            let chains = if self.faulty.contains(&from) { vec![parent, parent] } else { vec![parent] };
                            self.at(self.sh.now + SLOT_MS, Act::Make(from, self.starts[from], slot, chains));
                        }
                    }
                    Out::Timers(slot, standstill) => {
                        // `Timers::set_timeouts` and `calculate_timeout_multiplier`
                        let windows = standstill.map_or(0, |s| slot.saturating_sub(s) / window());
                        let wait = (DELTA_TIMEOUT_MS as f64 * 1.05f64.powi(windows as i32)) as u64;
                        let start = self.starts[from];
                        let t = self.sh.now + wait;
                        self.at(t + SLOT_MS, Act::Timer(from, start, VotorEvent::TimeoutCrashedLeader(slot)));
                        for (i, s) in (slot..=window_end(slot)).enumerate() {
                            self.at(t + SLOT_MS * (i as u64 + 1), Act::Timer(from, start, VotorEvent::Timeout(s)));
                        }
                    }
                }
            }
        }
    }

    pub fn trace_text(&self) -> String {
        let sh = &self.sh;
        let mut t = format!("crust/votor-trace/v1\nvoters {}\nfaulty{}\n", sh.nodes,
            self.faulty.iter().map(|f| format!(" {f}")).collect::<String>());
        for table in &sh.tables {
            t += &format!("table{}\n", table.iter().map(|s| format!(" {s}")).collect::<String>());
        }
        for b in &sh.blocks {
            t += &format!("block {} {}\n", b.slot, b.parent);
        }
        t + "events\n" + &sh.trace.join("\n") + "\n"
    }

    pub fn report(&self) -> Value {
        let sh = &self.sh;
        let honest: Vec<&Node> = self.nodes.iter().filter(|n| !n.evil).collect();
        // Which blocks did anybody see final, how, and after how long?
        let mut all: BTreeMap<usize, (bool, u64)> = BTreeMap::new();
        let (mut waits, mut fast, mut slow) = (vec![], 0, 0);
        for n in &honest {
            for (b, (f, t)) in &n.final_log {
                let e = all.entry(*b).or_insert((false, *t));
                *e = (e.0 | f, e.1.min(*t));
                if *f { fast += 1 } else { slow += 1 }
                waits.push(t - sh.blocks[*b].made);
            }
        }
        waits.sort();
        let pick = |p: usize| waits.get((waits.len().max(1) - 1) * p / 100);
        let mut kinds: BTreeMap<&str, usize> = BTreeMap::new();
        for (_, v) in &sh.votes {
            *kinds.entry(match v {
                Vote::Notarize(_) => "notarize", Vote::Finalize(_) => "finalize", Vote::Skip(_) => "skip",
                Vote::NotarizeFallback(_) => "notarize_fallback", Vote::SkipFallback(_) => "skip_fallback",
                Vote::Genesis(_) => "genesis",
            }).or_default() += 1;
        }
        json!({
            "blocks": sh.blocks.len() - 1,
            "votes": sh.votes.len(),
            "votes_by_kind": kinds,
            "final_blocks": all.iter().map(|(b, (f, t))| json!([b, sh.blocks[*b].slot, f, sh.blocks[*b].made, t])).collect::<Vec<_>>(),
            "final_seen_fast": fast,
            "final_seen_slow": slow,
            "skipped_slots": self.skips,
            "wait_ms": {"p50": pick(50), "p95": pick(95), "max": waits.last()},
            "nodes": self.nodes.iter().map(|n| json!({
                "id": n.id, "key": n.key().to_string(), "faulty": n.evil, "starts": self.starts[n.id] + 1, "root": n.history.root(),
                "highest_final": n.final_log.keys().map(|b| sh.blocks[*b].slot).max(),
                "final": n.final_log.keys().collect::<Vec<_>>(),
            })).collect::<Vec<_>>(),
        })
    }
}
