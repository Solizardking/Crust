// Standalone deterministic differential reference harness for CA-07.
// Prints JSON-lines matching the ABI encoding in generated/log_core.crust so
// any host with rustc can compare Rust vs Crust directly with zero dependencies.
//
// Example (with rust-lang/log checked out at 38d4dd42):
//   rustc --edition 2021 research/crust-anything/ca07-log/diff_harness.rs -o /tmp/ca07_diff
//   /tmp/ca07_diff
//
// Note: rustc/cargo are NOT installed on the authoring host; this harness is
// provided for reproducible external differential verification.

#[repr(usize)]
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum Level {
    Error = 1,
    Warn = 2,
    Info = 3,
    Debug = 4,
    Trace = 5,
}

#[repr(usize)]
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum LevelFilter {
    Off = 0,
    Error = 1,
    Warn = 2,
    Info = 3,
    Debug = 4,
    Trace = 5,
}

static LOG_LEVEL_NAMES: [&str; 6] = ["OFF", "ERROR", "WARN", "INFO", "DEBUG", "TRACE"];

fn level_from_usize(u: usize) -> Option<Level> {
    match u {
        1 => Some(Level::Error),
        2 => Some(Level::Warn),
        3 => Some(Level::Info),
        4 => Some(Level::Debug),
        5 => Some(Level::Trace),
        _ => None,
    }
}

fn level_filter_from_usize(u: usize) -> Option<LevelFilter> {
    match u {
        0 => Some(LevelFilter::Off),
        1 => Some(LevelFilter::Error),
        2 => Some(LevelFilter::Warn),
        3 => Some(LevelFilter::Info),
        4 => Some(LevelFilter::Debug),
        5 => Some(LevelFilter::Trace),
        _ => None,
    }
}

fn ord_code(o: std::cmp::Ordering) -> u8 {
    match o {
        std::cmp::Ordering::Less => 0,
        std::cmp::Ordering::Equal => 1,
        std::cmp::Ordering::Greater => 2,
    }
}

fn main() {
    let levels = [Level::Error, Level::Warn, Level::Info, Level::Debug, Level::Trace];
    let filters = [
        LevelFilter::Off,
        LevelFilter::Error,
        LevelFilter::Warn,
        LevelFilter::Info,
        LevelFilter::Debug,
        LevelFilter::Trace,
    ];

    for lv in levels {
        let u = lv as usize;
        let inc = level_from_usize(u + 1).unwrap_or(lv) as usize;
        let dec = level_from_usize(u.saturating_sub(1)).unwrap_or(lv) as usize;
        println!(
            "{{\"fn\":\"level\",\"u\":{},\"str\":\"{}\",\"inc\":{},\"dec\":{}}}",
            u, LOG_LEVEL_NAMES[u], inc, dec
        );
        for lf in filters {
            let f = lf as usize;
            println!(
                "{{\"fn\":\"cmp\",\"lv\":{},\"lf\":{},\"eq\":{},\"ord\":{}}}",
                u,
                f,
                u == f,
                ord_code(u.cmp(&f))
            );
        }
    }
    for lf in filters {
        let f = lf as usize;
        let inc = level_filter_from_usize(f + 1).unwrap_or(lf) as usize;
        let dec = level_filter_from_usize(f.saturating_sub(1)).unwrap_or(lf) as usize;
        println!(
            "{{\"fn\":\"level_filter\",\"u\":{},\"str\":\"{}\",\"inc\":{},\"dec\":{},\"to_level\":{}}}",
            f,
            LOG_LEVEL_NAMES[f],
            inc,
            dec,
            level_from_usize(f).map(|l| l as usize).unwrap_or(0)
        );
    }
}
