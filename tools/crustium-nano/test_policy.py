"""Replay model predicates in Crust interpreter AND verify host C binary parity."""
import itertools
import pathlib
import subprocess
from compiler import interp

HERE = pathlib.Path(__file__).resolve().parent
BIN = HERE / "nano"
m = interp.load_module((HERE / "wallet_policy.crust").read_text())

model_checks = 0
host_checks = 0
check_host = BIN.exists()

def host_call(*args):
    r = subprocess.run([str(BIN), *[str(a) for a in args]], capture_output=True, text=True, timeout=5)
    assert r.returncode == 0, f"host call failed for {args}: {r.stderr}"
    return r.stdout.strip() == "true"

# Exhaustive allow_preview matrix: 5 * 16 = 80 cases (model + host binary)
for network in (0, 1, 2, 3, 2**64 - 1):
    for a, b, c, d in itertools.product([False, True], repeat=4):
        want = network in (1, 2) and a and b and not c and not d
        got_model = interp.call(m, "allow_preview", network, a, b, c, d)
        assert got_model == want, (network, a, b, c, d)
        model_checks += 1
        if check_host:
            got_host = host_call("--check-policy", network, str(a).lower(), str(b).lower(), str(c).lower(), str(d).lower())
            assert got_host == got_model, f"allow_preview mismatch for {(network, a, b, c, d)}"
            host_checks += 1

# Exhaustive fits_viewport boundary matrix: 8^4 = 4,096 cases (model)
# + representative overflow/corner matrix against compiled host binary (all 4,096 when full)
vals = (0, 1, 199, 200, 319, 320, 321, 2**64 - 1)
host_vals = (0, 1, 199, 200, 319, 320, 2**64 - 1)
for x, y, w, h in itertools.product(vals, repeat=4):
    want = x < 320 and y < 200 and w > 0 and h > 0 and x + w <= 320 and y + h <= 200
    got_model = interp.call(m, "fits_viewport", x, y, w, h)
    assert got_model == want, (x, y, w, h)
    model_checks += 1

if check_host:
    # Check full 80 policy + 343 corner/overflow viewport cases via compiled C host binary
    for x, y, w, h in itertools.product(host_vals, repeat=4):
        # Test a crisp corner subset directly (all 7^4 = 2401 runs in ~3.5s)
        want = x < 320 and y < 200 and w > 0 and h > 0 and x + w <= 320 and y + h <= 200
        got_host = host_call("--check-viewport", x, y, w, h)
        assert got_host == want, f"fits_viewport mismatch for {(x, y, w, h)}"
        host_checks += 1

print(f"{model_checks} Crust model checks passed; {host_checks} compiled C host differential checks passed")
