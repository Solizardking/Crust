//! Five real Agave 4.5.2 validators, each in its own process, on a loopback device and nothing else.
//!
//!     unshare -rn python3 run.py PROGRAM NEW_FOLDER ...      (run.py brings the loopback device up and starts this)
//!
//! Their stake is unequal. They are killed with SIGKILL at moments that nobody chose, one at a time and all at once.
//! Validator 3 also loses its saved vote history, so it can vote twice for a slot. That is the only way to a double
//! vote here: no vote is made, changed or sent by this program, and nothing in it can reach another machine.
//!
//! A third argument asks for a round with power cuts instead. Linux stops an ext4 file system of validator 3 in one moment,
//! without writing what is still in memory (`EXT4_IOC_SHUTDOWN`, made for such tests), and the process is killed.
//!   disk    the file system holds its whole ledger. One cut.
//!   power   it holds only the saved votes. Eight cuts.
//!   synced  the same, with a validator that waits for the disk before a vote leaves.
//! They need root for the mount: `unshare -nm` in place of `unshare -rn`.
//!
//! The keys are made here. Each goes to its own process through a pipe, lives in memory and is never written.
use {
    agave_feature_set::FeatureSet,
    agave_votor::{
        vote_history::VoteHistory,
        vote_history_storage::{FileVoteHistoryStorage, Result as VoteResult, SavedVoteHistoryVersions, VoteHistoryStorage},
    },
    arc_swap::ArcSwap,
    log::info,
    solana_account::Account,
    solana_accounts_db::utils::create_accounts_run_dir,
    solana_cluster_type::ClusterType,
    solana_commitment_config::CommitmentConfig,
    solana_core::{
        consensus::tower_storage::FileTowerStorage,
        validator::{Validator, ValidatorConfig, ValidatorStartProgress, ValidatorTpuConfig},
    },
    solana_epoch_schedule::EpochSchedule,
    solana_gossip::{cluster_info::{DEFAULT_NUM_VOTOR_QUIC_ENDPOINTS, NodeConfig}, contact_info::ContactInfo, node::Node},
    solana_keypair::Keypair,
    solana_ledger::{blockstore::create_new_ledger, blockstore_options::LedgerColumnOptions, shred::filter::TurbineModeKind},
    solana_local_cluster::{integration_tests::DEFAULT_NODE_STAKE, local_cluster::DEFAULT_MINT_LAMPORTS},
    solana_net_utils::{SocketAddrSpace, multihomed_sockets::BindIpAddrs},
    solana_program_binaries::core_bpf_programs,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_rpc_client::rpc_client::RpcClient,
    solana_runtime::genesis_utils::{ValidatorVoteKeypairs, create_genesis_config_with_vote_accounts_and_cluster_type},
    solana_shred_version::compute_shred_version,
    solana_signer::Signer,
    std::{
        collections::HashMap,
        fs::{File, create_dir_all, remove_dir, remove_file, rename},
        io::{BufRead, BufReader, Write},
        net::{IpAddr, Ipv4Addr, SocketAddr, UdpSocket},
        num::NonZero,
        os::fd::AsRawFd,
        path::{Path, PathBuf},
        process::{Child, ChildStdin, Command, Stdio},
        sync::{Arc, RwLock},
        time::{Duration, Instant},
    },
};

const LOG: &str = "error,crust_local_votor=info,agave_votor::event_handler=info";
/// In percent. Validator 3, the one that forgets, has less than the 20% that the protocol allows to be faulty.
const STAKES: [u64; 5] = [30, 25, 18, 15, 12];
const FORGETS: usize = 3;
/// Each start of a process gets this many ports of its own.
const PORTS: u16 = 64;

/// What validator 3 loses.
#[derive(Clone, Copy, PartialEq)]
enum Loss {
    /// The file with its votes is deleted.
    History,
    Disk,
    Power,
    Synced,
}

/// Agave's own storage, and then it waits until the disk has the file and its name. The vote leaves only after that.
struct Synced(FileVoteHistoryStorage, Pubkey);

impl VoteHistoryStorage for Synced {
    fn load(&self, node: &Pubkey) -> VoteResult<VoteHistory> {
        self.0.load(node)
    }

    fn store(&self, history: &SavedVoteHistoryVersions) -> VoteResult<()> {
        self.0.store(history)?;
        File::open(self.0.filename(&self.1))?.sync_all()?;
        Ok(File::open(&self.0.vote_history_path)?.sync_all()?)
    }
}

macro_rules! note { ($($x:tt)*) => { info!(target: "crust_local_votor", "CRUST {}", format!($($x)*)) } }

fn alone() {
    let devices: Vec<String> = std::fs::read_to_string("/proc/net/dev").unwrap().lines().skip(2).map(|l| l.split(':').next().unwrap().trim().to_string()).collect();
    assert_eq!(devices, ["lo"], "refused: this process can see a network. Start it with unshare -rn");
}

/// One validator. The first line on stdin holds its keys, and later lines cut and join its network.
fn node(ledger: PathBuf, votes: PathBuf, shred_version: u16, port: u16, first_start: bool, synced: bool) {
    let mut lines = BufReader::new(std::io::stdin()).lines();
    let first = lines.next().unwrap().unwrap();
    let mut words = first.split(' ');
    let mut key = || Arc::new(Keypair::try_from_base58_string(words.next().unwrap()).unwrap());
    let (identity, vote) = (key(), key());
    let entries: Vec<ContactInfo> = words.map(|a| ContactInfo::new_gossip_entry_point(&a.parse().unwrap())).collect();
    // Agave's test ports are handed out per process and can meet a port that another process has open. These can't.
    let local = IpAddr::V4(Ipv4Addr::LOCALHOST);
    let mut node = Node::new_with_external_ip(
        &identity.pubkey(),
        NodeConfig {
            bind_ip_addrs: BindIpAddrs::new(vec![local]).unwrap(),
            gossip_port: port,
            port_range: (port, port + PORTS - 2),
            advertised_ip: local,
            public_tpu_addr: None,
            public_tpu_forwards_addr: None,
            public_tvu_addr: None,
            num_tvu_receive_sockets: NonZero::new(1).unwrap(),
            num_tvu_retransmit_sockets: NonZero::new(1).unwrap(),
            num_quic_endpoints: NonZero::new(1).unwrap(),
            num_votor_quic_endpoints: DEFAULT_NUM_VOTOR_QUIC_ENDPOINTS,
        },
    );
    node.info.set_rpc(SocketAddr::new(local, port + PORTS - 2)).unwrap();
    node.info.set_rpc_pubsub(SocketAddr::new(local, port + PORTS - 1)).unwrap();
    node.info.set_shred_version(shred_version);
    println!("{} {}", node.info.gossip().unwrap(), node.info.rpc().unwrap());

    let mut config = ValidatorConfig {
        // Only at the very first start. Agave takes it for a planned restart of the whole cluster, and drops old votes then.
        wait_for_supermajority: first_start.then_some(0),
        votor_peer_overrides: Arc::new(ArcSwap::from_pointee(HashMap::new())),
        rpc_addrs: Some((node.info.rpc().unwrap(), node.info.rpc_pubsub().unwrap())),
        account_paths: vec![create_accounts_run_dir(ledger.join("accounts")).unwrap()],
        tower_storage: Arc::new(FileTowerStorage::new(ledger.clone())),
        vote_history_storage: if synced { Arc::new(Synced(FileVoteHistoryStorage::new(votes), identity.pubkey())) } else { Arc::new(FileVoteHistoryStorage::new(votes)) },
        ..ValidatorConfig::default_for_test()
    };
    config.accounts_db_config.bank_hash_details_dir = ledger.clone();
    config.snapshot_config.full_snapshot_archives_dir = ledger.clone();
    config.snapshot_config.incremental_snapshot_archives_dir = ledger.clone();
    config.snapshot_config.bank_snapshots_dir = ledger.join("snapshots");
    let (peers, turbine) = (config.votor_peer_overrides.clone(), config.turbine_mode.clone());
    let nowhere = UdpSocket::bind("127.0.0.1:0").unwrap();

    std::thread::spawn(move || {
        for line in lines {
            let line = line.unwrap();
            let mut words = line.split(' ');
            match words.next().unwrap() {
                // Votes and certificates for these do not leave, and `deaf` means that no shred arrives.
                "cut" => {
                    if words.next().unwrap() == "deaf" {
                        turbine.set(TurbineModeKind::TurbineAndRepairDisabled);
                    }
                    peers.store(Arc::new(words.map(|p| (p.parse::<Pubkey>().unwrap(), Some(nowhere.local_addr().unwrap()))).collect()));
                }
                "join" => {
                    turbine.set(TurbineModeKind::Enabled);
                    peers.store(Arc::default());
                }
                other => panic!("unknown order {other}"),
            }
        }
        std::process::exit(0); // the supervisor is gone
    });
    let validator = Validator::new(
        node,
        identity,
        &ledger,
        &vote.pubkey(),
        Arc::new(RwLock::new(vec![vote.clone()])),
        entries,
        &config,
        None,
        Arc::new(RwLock::new(ValidatorStartProgress::default())),
        SocketAddrSpace::Unspecified,
        ValidatorTpuConfig::new_for_tests(),
        Arc::new(RwLock::new(None)),
        None,
    )
    .expect("a validator did not start");
    validator.join();
}

struct Process {
    child: Child,
    orders: ChildStdin,
    gossip: SocketAddr,
    rpc: RpcClient,
}

struct Network {
    folder: PathBuf,
    shred_version: u16,
    keys: Vec<ValidatorVoteKeypairs>,
    running: Vec<Option<Process>>,
    starts: Vec<usize>,
    /// The cut that is in force: for each validator whom it can't reach, and whether it is deaf.
    cut: Vec<Option<(Vec<usize>, bool)>>,
    seed: u64,
    /// The highest final slot reported so far. A validator that replays its ledger reports older ones for a while.
    best: u64,
    loss: Loss,
}

impl Network {
    fn ledger(&self, i: usize) -> PathBuf {
        self.folder.join(format!("ledger-{i}"))
    }

    fn random(&mut self, below: u64) -> u64 {
        self.seed = self.seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.seed >> 33) % below
    }

    fn start(&mut self, i: usize) {
        let log = File::create(self.folder.join(format!("node-{i}-{}.log", self.starts[i]))).unwrap();
        let port = 20000 + PORTS * self.starts.iter().sum::<usize>() as u16;
        let mut child = Command::new(std::env::current_exe().unwrap())
            .args(["node", self.ledger(i).to_str().unwrap(), self.votes(i).to_str().unwrap(), &self.shred_version.to_string(), &port.to_string(), &(self.starts[i] == 0).to_string(), &(self.loss == Loss::Synced).to_string()])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(log)
            .spawn()
            .unwrap();
        let mut orders = child.stdin.take().unwrap();
        let entries: String = self.running.iter().flatten().map(|p| format!(" {}", p.gossip)).collect();
        writeln!(orders, "{} {}{entries}", self.keys[i].node_keypair.to_base58_string(), self.keys[i].vote_keypair.to_base58_string()).unwrap();
        let mut said = String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut said).unwrap();
        let (gossip, rpc) = said.trim().split_once(' ').unwrap();
        let rpc = RpcClient::new_with_timeout_and_commitment(format!("http://{rpc}"), Duration::from_millis(500), CommitmentConfig::finalized());
        note!("{} {i}", if self.starts[i] == 0 { "start" } else { "restart" });
        self.starts[i] += 1;
        self.running[i] = Some(Process { child, orders, gossip: gossip.parse().unwrap(), rpc });
        self.order(i);
    }

    /// SIGKILL: the process gets no moment to finish or save anything.
    fn kill(&mut self, i: usize) {
        let mut p = self.running[i].take().unwrap();
        p.child.kill().unwrap();
        p.child.wait().unwrap();
        note!("killed {i}");
    }

    fn disk(&self) -> String {
        self.folder.join("disk").to_str().unwrap().to_string()
    }

    fn mount(&self) {
        run("mount", &["-t", "ext4", "-o", "loop", &self.disk(), self.votes(FORGETS).to_str().unwrap()]);
    }

    /// Where its saved votes are.
    fn votes(&self, i: usize) -> PathBuf {
        if i == FORGETS && matches!(self.loss, Loss::Power | Loss::Synced) { self.folder.join("votes") } else { self.ledger(i) }
    }

    fn history(&self, i: usize) -> PathBuf {
        self.votes(i).join(format!("vote_history-{}.bin", self.keys[i].node_keypair.pubkey()))
    }

    /// The file system of this validator stops in one moment, and nothing that is still in memory reaches the disk.
    fn power_cut(&mut self, i: usize) {
        let written = |p: PathBuf| std::fs::metadata(p).and_then(|m| m.modified()).ok();
        let root = File::open(self.votes(i)).unwrap();
        let before = written(self.history(i)).unwrap();
        let flag: u32 = 2; // EXT4_GOING_FLAGS_NOLOGFLUSH
        assert_eq!(unsafe { libc::ioctl(root.as_raw_fd(), 0x8004587d, &flag) }, 0, "{}", std::io::Error::last_os_error());
        let mut p = self.running[i].take().unwrap();
        p.child.kill().unwrap();
        p.child.wait().unwrap();
        drop(root);
        run("umount", &[self.votes(i).to_str().unwrap()]);
        self.mount();
        match written(self.history(i)) {
            Some(t) => note!("power cut {i}: the vote history is {} ms older than it was", before.duration_since(t).map_or(0, |d| d.as_millis())),
            None => note!("power cut {i}: there is no vote history"),
        }
    }

    fn order(&mut self, i: usize) {
        let line = match &self.cut[i] {
            None => "join".to_string(),
            Some((who, deaf)) => who.iter().fold(format!("cut {}", if *deaf { "deaf" } else { "hears" }), |l, j| format!("{l} {}", self.keys[*j].node_keypair.pubkey())),
        };
        if let Some(p) = &mut self.running[i] {
            writeln!(p.orders, "{line}").unwrap();
        }
    }

    /// Cuts the network into these groups. Validators in a `deaf` group get no shreds from anyone.
    fn cut(&mut self, groups: &[(&[usize], bool)]) {
        for (group, deaf) in groups {
            for &i in *group {
                self.cut[i] = Some(((0..STAKES.len()).filter(|j| !group.contains(j)).collect(), *deaf));
                self.order(i);
            }
        }
        note!("cut {groups:?}");
    }

    fn join(&mut self) {
        for i in 0..STAKES.len() {
            self.cut[i] = None;
            self.order(i);
        }
        note!("joined");
    }

    /// The last final slot that each of these validators reports, 0 if it does not answer.
    fn finals(&self, who: &[usize]) -> Vec<u64> {
        who.iter().map(|&i| self.running[i].as_ref().map_or(0, |p| p.rpc.get_slot().unwrap_or(0))).collect()
    }

    /// Waits until each of these validators reports `more` final slots than any did before.
    fn advance(&mut self, who: &[usize], more: u64) {
        let (start, from) = (Instant::now(), self.best.max(*self.finals(who).iter().max().unwrap()));
        while *self.finals(who).iter().min().unwrap() < from + more {
            assert!(start.elapsed() < Duration::from_secs(90), "no progress from {from}: {:?}", self.finals(who));
            std::thread::sleep(Duration::from_millis(200));
        }
        let now = self.finals(who);
        self.best = *now.iter().max().unwrap();
        note!("advanced {who:?} from {from} to {now:?} in {} ms", start.elapsed().as_millis());
    }
}

fn pause(ms: u64) {
    std::thread::sleep(Duration::from_millis(ms));
}

fn genesis(keys: &[ValidatorVoteKeypairs]) -> solana_genesis_config::GenesisConfig {
    let stakes = STAKES.iter().map(|s| s * DEFAULT_NODE_STAKE / 10).collect();
    let mut g = create_genesis_config_with_vote_accounts_and_cluster_type(DEFAULT_MINT_LAMPORTS, keys, stakes, ClusterType::Development, FeatureSet::all_enabled()).genesis_config;
    g.accounts.extend(core_bpf_programs(&Rent::default(), |_| true).into_iter().map(|(k, a)| (k, Account::from(a))));
    g.epoch_schedule = EpochSchedule::custom(8192, 8192, false);
    g.poh_config.hashes_per_tick = None;
    g
}

fn run(program: &str, args: &[&str]) {
    assert!(Command::new(program).args(args).status().unwrap().success(), "{program} {args:?}");
}

fn supervise(folder: &Path, slots: u64, seed: u64, loss: Loss) {
    let keys: Vec<_> = std::iter::repeat_with(ValidatorVoteKeypairs::new_rand).take(STAKES.len()).collect();
    let genesis = genesis(&keys);
    let all = [0, 1, 2, 3, 4];
    let mut net = Network { folder: folder.to_path_buf(), shred_version: compute_shred_version(&genesis.hash(), None), keys, running: all.map(|_| None).into(), starts: vec![0; 5], cut: vec![None; 5], seed, best: 0, loss };
    for i in all {
        create_dir_all(net.ledger(i)).unwrap();
        if i == FORGETS && loss != Loss::History {
            create_dir_all(net.votes(i)).unwrap();
            File::create(net.disk()).unwrap().set_len(4 << 30).unwrap();
            run("mkfs.ext4", &["-q", &net.disk()]);
            net.mount();
        }
        create_new_ledger(&net.ledger(i), &genesis, 64 << 20, LedgerColumnOptions::default()).unwrap();
        note!("node {i} {} stake {}{}", net.keys[i].node_keypair.pubkey(), STAKES[i], if i == FORGETS && loss != Loss::Synced { " forgets" } else { "" });
    }
    if loss != Loss::History {
        run("sync", &["-f", net.votes(FORGETS).to_str().unwrap()]);
    }
    note!("seed {seed}");
    for i in all {
        net.start(i);
    }

    note!("phase all");
    net.advance(&all, slots);
    if loss == Loss::History {
        kills(&mut net, slots);
    } else if loss == Loss::Disk {
        note!("phase disk");
        let wait = net.random(5000);
        pause(wait);
        net.power_cut(FORGETS);
        net.start(FORGETS);
        pause(20000);
        net.advance(&[0, 1, 2, 4], slots);
        let (mine, best) = (net.finals(&[FORGETS])[0], net.best);
        note!("20 s later validator {FORGETS} has replayed up to final slot {mine}, the others {best}: {}", if mine + 10 < best { "stuck" } else { "follows" });
    } else {
        // With the network in order, and then in the same cut as below.
        for cut in [false, true] {
            note!("phase power{}", if cut { "cut" } else { "" });
            for _ in 0..4 {
                if cut {
                    net.cut(&[(&[0], true), (&[1, 4], true), (&[2, 3], true)]);
                }
                let wait = 500 + net.random(3000);
                pause(wait);
                net.power_cut(FORGETS);
                net.start(FORGETS);
                if cut {
                    pause(5000);
                    net.join();
                }
                net.advance(&all, slots / 2);
            }
        }
    }
    for i in all {
        net.kill(i);
    }
    if loss == Loss::Disk {
        let (ledger, copy) = (net.ledger(FORGETS), folder.join("copy"));
        run("cp", &["-a", ledger.to_str().unwrap(), copy.to_str().unwrap()]);
        run("umount", &[ledger.to_str().unwrap()]);
        remove_dir(&ledger).unwrap();
        rename(copy, ledger).unwrap();
    }
    note!("end");
}

fn kills(net: &mut Network, slots: u64) {
    let all = [0, 1, 2, 3, 4];
    // 67% against 33%. Only the large side may go on.
    note!("phase uneven");
    net.cut(&[(&[0, 1, 4], false), (&[2, 3], true)]);
    pause(3000);
    let before = net.finals(&[2, 3]);
    net.advance(&[0, 1, 4], slots);
    let after = net.finals(&[2, 3]);
    note!("small side {before:?} then {after:?}");
    assert_eq!(before, after, "a block became final with a third of the stake");
    net.join();
    net.advance(&all, slots);

    note!("phase kills");
    for round in 0..12 {
        let i = [0, 1, 2, 4][round % 4];
        let (wait, off) = (300 + net.random(1500), net.random(1200));
        pause(wait);
        net.kill(i);
        pause(off);
        net.start(i);
        if round % 4 == 3 {
            net.advance(&all, 8);
        }
    }
    net.advance(&all, slots);

    note!("phase outage");
    for _ in 0..2 {
        let wait = net.random(1500);
        pause(wait);
        for i in all {
            net.kill(i);
        }
        for i in all {
            net.start(i);
        }
        net.advance(&all, slots / 2);
    }

    // Nobody can make a block final here, so votes for the newest slots stay open. Validator 3 forgets its own.
    note!("phase forgets");
    for _ in 0..4 {
        net.cut(&[(&[0], true), (&[1, 4], true), (&[2, 3], true)]);
        let wait = 500 + net.random(1500);
        pause(wait);
        net.kill(FORGETS);
        remove_file(net.history(FORGETS)).unwrap();
        note!("forgot {FORGETS}");
        net.start(FORGETS);
        pause(5000);
        net.join();
        net.advance(&all, slots / 2);
    }
}

fn main() {
    alone();
    agave_logger::setup_with_default(LOG);
    let args: Vec<String> = std::env::args().collect();
    if args[1] == "node" {
        node(args[2].clone().into(), args[3].clone().into(), args[4].parse().unwrap(), args[5].parse().unwrap(), args[6].parse().unwrap(), args[7].parse().unwrap());
    } else {
        let loss = match args.get(3).map(String::as_str) {
            None => Loss::History,
            Some("disk") => Loss::Disk,
            Some("power") => Loss::Power,
            Some("synced") => Loss::Synced,
            Some(other) => panic!("unknown round {other}"),
        };
        supervise(&std::env::current_dir().unwrap(), args[1].parse().unwrap(), args[2].parse().unwrap(), loss);
    }
}
