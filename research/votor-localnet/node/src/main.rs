//! Four real Agave 4.5.2 validators in one process, on a loopback device and nothing else.
//!
//!     unshare -rn python3 run.py ...      (run.py brings the loopback device up and starts this)
//!
//! The keys are made here, live in memory and are never written. The ledgers go to FARF_DIR.
//! Nothing here votes twice or changes a vote. It only stops a validator, starts it again, and cuts the network in two.
use {
    arc_swap::ArcSwap,
    log::info,
    solana_commitment_config::CommitmentConfig,
    solana_core::validator::ValidatorConfig,
    solana_ledger::shred::filter::TurbineModeKind,
    solana_local_cluster::{
        cluster::Cluster,
        integration_tests::{DEFAULT_NODE_STAKE, ValidatorKeys},
        local_cluster::{ClusterConfig, LocalCluster},
    },
    solana_net_utils::SocketAddrSpace,
    solana_signer::Signer,
    std::{
        collections::HashMap,
        net::UdpSocket,
        sync::Arc,
        time::{Duration, Instant},
    },
};

const NODES: usize = 4;
const ANY: SocketAddrSpace = SocketAddrSpace::Unspecified;

/// Every device that this process can see.
fn devices() -> Vec<String> {
    std::fs::read_to_string("/proc/net/dev").unwrap().lines().skip(2).map(|l| l.split(':').next().unwrap().trim().to_string()).collect()
}

/// The lowest and highest final slot over the running validators.
fn final_slots(cluster: &LocalCluster) -> (u64, u64) {
    let slots: Vec<u64> = cluster
        .get_node_pubkeys()
        .iter()
        .map(|key| cluster.build_rpc_client_with_commitment(key, CommitmentConfig::finalized()).unwrap().get_slot().unwrap_or(0))
        .collect();
    (*slots.iter().min().unwrap(), *slots.iter().max().unwrap())
}

/// Waits until every running validator has `more` new final slots.
fn advance(cluster: &LocalCluster, phase: &str, more: u64) {
    let (start, goal) = (Instant::now(), final_slots(cluster).1 + more);
    info!("CRUST phase {phase} from {}", goal - more);
    while final_slots(cluster).0 < goal {
        assert!(start.elapsed() < Duration::from_secs(90), "{phase}: no progress to {goal}, at {:?}", final_slots(cluster));
        std::thread::sleep(Duration::from_millis(200));
    }
    info!("CRUST done {phase} at {:?} after {} ms", final_slots(cluster), start.elapsed().as_millis());
}

fn main() {
    assert_eq!(devices(), ["lo"], "refused: this process can see a network. Start it with unshare -rn");
    let slots: u64 = std::env::args().nth(1).map_or(16, |a| a.parse().unwrap());
    agave_logger::setup_with_default("error,crust_local_votor=info,agave_votor=trace,agave_votor::voting_service=info");

    let keys: Vec<ValidatorKeys> = std::iter::repeat_with(ValidatorKeys::new).take(NODES).collect();
    let ids: Vec<_> = keys.iter().map(|k| k.node_keypair.pubkey()).collect();
    let configs: Vec<ValidatorConfig> = (0..NODES)
        .map(|_| ValidatorConfig { wait_for_supermajority: Some(0), votor_peer_overrides: Arc::new(ArcSwap::from_pointee(HashMap::new())), ..ValidatorConfig::default_for_test() })
        .collect();
    let peers: Vec<_> = configs.iter().map(|c| c.votor_peer_overrides.clone()).collect();
    let turbine: Vec<_> = configs.iter().map(|c| c.turbine_mode.clone()).collect();
    let mut cluster = LocalCluster::new(
        &mut ClusterConfig {
            validator_keys: Some(keys.into_iter().map(|k| (k, true)).collect()),
            validator_configs: configs,
            node_stakes: vec![DEFAULT_NODE_STAKE; NODES],
            slots_per_epoch: 8192,
            stakers_slot_offset: 8192,
            skip_warmup_slots: true,
            ..ClusterConfig::default()
        },
        ANY,
    );
    for (i, id) in ids.iter().enumerate() {
        info!("CRUST node {i} {id} ledger {}", cluster.ledger_path(id).display());
    }

    advance(&cluster, "all", slots);

    // One of four off: 75% is enough for the slow path and too little for the fast one.
    let off = cluster.exit_node(&ids[3]);
    info!("CRUST stopped 3");
    advance(&cluster, "three", slots);

    info!("CRUST restart 3");
    cluster.restart_node(&ids[3], off, ANY);
    advance(&cluster, "back", slots);

    // Two halves. Votes and certificates do not cross, and no shred arrives anywhere. 50% is too little for any certificate.
    let nowhere = UdpSocket::bind("127.0.0.1:0").unwrap();
    let hole = nowhere.local_addr().unwrap();
    for (i, mine) in peers.iter().enumerate() {
        mine.store(Arc::new(ids.iter().enumerate().filter(|(j, _)| j / 2 != i / 2).map(|(_, id)| (*id, Some(hole))).collect()));
        turbine[i].set(TurbineModeKind::TurbineAndRepairDisabled);
    }
    info!("CRUST cut");
    std::thread::sleep(Duration::from_secs(3));
    let before = final_slots(&cluster);
    std::thread::sleep(Duration::from_secs(8));
    let after = final_slots(&cluster);
    info!("CRUST while cut {before:?} then {after:?}");
    assert_eq!(before.1, after.1, "a block became final with half of the stake");
    for (i, mine) in peers.iter().enumerate() {
        mine.store(Arc::new(HashMap::new()));
        turbine[i].set(TurbineModeKind::Enabled);
    }
    info!("CRUST joined");
    advance(&cluster, "joined", slots);

    cluster.close_preserve_ledgers();
    info!("CRUST end");
}
