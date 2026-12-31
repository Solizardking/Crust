# M1, first half: the reference answers, made again from source

**No Crust code ran here, and no Fang code. This is not a race.** Before Crust can be compared with anything on Fang's 60 blocks, somebody other than their authors has to get the same answers for them. Stock Agave 4.5.1 now has, on another machine.

| | |
|---|---|
| Corpus, made from source | 7 of 7 files are the pinned ones, byte for byte |
| State hash and compute units | the same for 60 of 60 blocks, 852,864,580 units |
| Swaps | 1,050,000, none failed |
| Accounts | 57,850 of 57,850 hold what the formula says |
| Planted mistakes | 8 of 8 refused, each for its own reason |
| Five rounds on 4 shared cloud processors | 31.2 to 38.0 s, 33.7 s in the middle |

An earlier full run on the same machine gave the same answers in 32.4 to 38.5 s. Everything is in [the receipt](receipts/m1-agave-4.5.1-small-x86_64.json), which [`agave_receipt.py`](agave_receipt.py) takes from the logs.

## What it does not say

- **Do not put these times beside the authors' 4.48 s.** Theirs come from 16 cores and other thread settings. The first of our rounds writes the hashes down, the other four compare them.
- The program is the authors' replay program with the published crates of Agave. It is no validator: no network, votes, leader or ledger.
- The blocks are synthetic. They are not trades of Nasdaq.
- A wrong signature usually breaks the chain of hashes first, so that mistake alone does not show that signatures are checked. The changed transaction does, and so does the forged signature in a block whose hashes all fit it. The same blocks without the forgery pass.
- Not done: Fang (it needs Bazel and a built Rattle), the whole day (24 GB of memory), another host, a reviewer.

## Again

Linux on x86-64, 5 GB of memory, about 7 GB of disk, Rust 1.100.1, cc, make, perl, patch, curl and Python 3. The build loads crates from crates.io. On 4 processors it took 7 minutes, and the runs about 5.

```sh
git clone https://github.com/BastianMIllan/rattlesnake && git -C rattlesnake checkout 1e53a939a419572d0c8eb5ca5b59030195f664b6
BIN=$PWD/bin WORK=$PWD/work rattlesnake/research/nasdaq-day/build.sh generator agave
cd benchmarks/fang-challenge     # in this repository; the paths below are the ones from above
for part in record rounds mistakes forged; do ./run_agave.sh rattlesnake bin /dev/shm/fang-m1 logs $part; done
python3 -B agave_receipt.py --upstream rattlesnake --corpus /dev/shm/fang-m1/small --logs logs --program bin/agave
```

## Next

The second half of M1 is Crust itself, now in [M1-CRUST.md](M1-CRUST.md): read the packed blocks, check every signature, run the 1,050,000 swaps in order, and come to the same 60 state hashes. The rows and the planted mistakes above are what it has to match. CV-17 is qualified against Agave 4.5.2, so it does not count for 4.5.1 before it has been checked against that version.

The blocks, the generator and the replay program are by Bastian Milan and the Rattlesnake authors, Apache-2.0. None of their files is copied here, and they have no part in this.
