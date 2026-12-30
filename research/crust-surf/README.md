# Crust Surf M0

Independent Crust research toward a lightweight browser for evidence-oriented agents, using Cloudflare Kitesurf as the engine foundation, not a fork of Chromium and not an official Cloudflare collaboration.

## Upstream
- Kitesurf source pinned at [8ff319c88fac563716dd1acfcff75d340fb8e750](https://github.com/cloudflare/kitesurf/tree/8ff319c88fac563716dd1acfcff75d340fb8e750).
- Apache-2.0; Cloudflare copyright and upstream NOTICE/licenses remain applicable if redistributing its engine. This folder contains independently written CDP-client code, not vendored engine binaries or source.
- Official [architecture announcement](https://blog.cloudflare.com/kitesurf-open-source/) and [README](https://github.com/cloudflare/kitesurf/blob/8ff319c88fac563716dd1acfcff75d340fb8e750/README.md).
- Rust/WASM rendering and DOM, JavaScript page runtime, Workers and CDP. Kitesurf is experimental; CDP coverage and web fidelity are partial.

## What runs now
A dependency-free Node 22+ fixture client, a local static page and deterministic observation digest. The client connects only to the fixed loopback CDP endpoint. It requests Kitesurf's documented resource and URL allowlist before opening the fixture. It bounds requests and rejects arbitrary navigation, arbitrary JavaScript, input actions and changed egress rules. No wallet, cookies, credential store, proxy endpoint, remote deployment or signing code. This is application-level refusal logic, **not** a complete browser sandbox or a formal proof of egress.

```sh
cd research/crust-surf
npm test
```

Local mock-transport unit tests pass (6/6). The real engine smoke exits on connection failure in the present environment; Docker/Bazel are absent. No runtime rendering result or performance comparison is claimed.

## Next local engine qualification
On an isolated lab with Docker and sufficient disk/memory, clone upstream at the exact pin, preserve its LICENSE and NOTICE, then build and start the pinned image:
```sh
git clone https://github.com/cloudflare/kitesurf.git
cd kitesurf
git checkout --detach 8ff319c88fac563716dd1acfcff75d340fb8e750
docker build -f docker/Dockerfile -t crust-surf-kitesurf:8ff319c .
# Use the documented Linux host-network arrangement only on a dedicated
# isolated machine with inbound access disabled. Do not publish CDP publicly.
docker run --rm --network host crust-surf-kitesurf:8ff319c
```
Then in a separate shell on the same isolated Linux lab:
```sh
cd Crust/research/crust-surf
npm run smoke
```
Check fixture output and digest, record exact engine image ID/source revision, environment, and native engine mode. The smoke is hardcoded to 127.0.0.1 and does not establish that a remotely hosted engine or cloud runtime has the same policies. Do not operate local Kitesurf on untrusted sites: upstream explicitly warns workerd local execution is not a hardened sandbox. Do not expose its unauthenticated CDP port or enable private-network access.

## Roadmap
M1: real engine and deterministic fixture suite; compare DOM, screenshots, CSS, JS and performance against Chromium using identical workloads. Capture actual CPU/RSS, latency and error denominators.
M2: typed Crust policy layer with scoped Z3/Lean checks and immutable execution receipts (hashes are evidence identifiers, not proof by themselves).
M3: isolated session and network-policy enforcement with independent adversarial tests, bounded resource use, credential exclusion and trusted user approvals.
M4: authenticated Cloudflare deployment only after review; no arbitrary public browser proxy. Worker deployment and paid Dynamic Workers plan require explicit owner approval. Integrate Studio and agent tools only after independently verified boundaries.

