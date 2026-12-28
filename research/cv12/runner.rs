// Native host adapter; arithmetic functions are generated from stock.crust.
use std::io::{self, BufRead, Write};
fn main() -> io::Result<()> {
    let stdin = io::stdin();
    let mut stdout = io::BufWriter::new(io::stdout().lock());
    for row in stdin.lock().lines() {
        let line = row?;
        let values: Vec<u64> = line.split_whitespace().map(str::parse::<u64>)
            .collect::<Result<_, _>>().map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "row"))?;
        let [source, dest, count] = values.as_slice() else {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "row width"));
        };
        let (source, dest, count) = (*source, *dest, *count);
        if permitted(source, dest, count) == Some(true) {
            let a = source_after(source, count).ok_or(io::Error::other("native source"))?;
            let b = dest_after(dest, count).ok_or(io::Error::other("native dest"))?;
            writeln!(stdout, "{a} {b}")?;
        } else {
            writeln!(stdout, "refused")?;
        }
        stdout.flush()?;
    }
    Ok(())
}
