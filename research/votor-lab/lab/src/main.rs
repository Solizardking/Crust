//! Many Votor nodes in one process, on a made-up network. Nothing is signed and nothing leaves
//! the process: a vote is a value, not a message with a signature.
//!
//! Agave's own files keep the vote history, the stake counters, the parent-ready state and the filter
//! for conflicting votes (`../agave`, unchanged copies). `node.rs` retells the rest of its event handling.

#[macro_use]
extern crate log;
// Agave's parent tracker uses the gossip crate for one thing: a name in its log lines.
extern crate self as solana_gossip;

pub mod cluster_info {
    pub struct ClusterInfo(pub solana_pubkey::Pubkey);
    impl ClusterInfo {
        pub fn id(&self) -> solana_pubkey::Pubkey {
            self.0
        }
    }
}

#[allow(dead_code)]
#[path = "../agave/common.rs"]
mod common;
#[allow(dead_code)]
#[path = "../agave/vote_history.rs"]
mod vote_history;
#[allow(dead_code)]
#[path = "../agave/vote_history_storage.rs"]
mod vote_history_storage;
mod consensus_pool;
mod event;
mod first_votes;
mod node;
mod world;

fn main() {
    let mut args = std::env::args().skip(1);
    let usage = "crust-votor-lab SCENARIO.json TRACE_FILE";
    let scenario = std::fs::read_to_string(args.next().expect(usage)).expect("scenario");
    let trace = args.next().expect(usage);
    let mut world = world::World::new(&serde_json::from_str(&scenario).expect("scenario is JSON"));
    world.run();
    std::fs::write(trace, world.trace_text()).expect("trace");
    println!("{}", world.report());
}
