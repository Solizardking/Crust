//! Agave's own tower, one vote at a time. No bank, no account, no key, no signature.
//! stdin: a line `[slot, slot, ...]` for each run. stdout: for each run, the tower after every vote, as `[root, [[slot, confirmations], ...]]`.
use solana_vote_program::vote_state::{handler::VoteStateHandler, process_slot_vote_unchecked};
use std::io::{stdin, BufRead};

fn main() {
    for line in stdin().lock().lines() {
        let slots: Vec<u64> = serde_json::from_str(&line.unwrap()).unwrap();
        let mut state = VoteStateHandler::default_v4();
        let towers: Vec<_> = slots
            .iter()
            .map(|slot| {
                process_slot_vote_unchecked(&mut state, *slot);
                let votes = &state.as_ref_v4().votes;
                (state.root_slot(), votes.iter().map(|v| (v.slot(), v.confirmation_count())).collect::<Vec<_>>())
            })
            .collect();
        println!("{}", serde_json::to_string(&towers).unwrap());
    }
}
