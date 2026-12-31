#!/usr/bin/env python3
"""Reproducible local FireCrust benchmark baseline (synthetic redistributable corpus)."""
import hashlib
import json
import os
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BIN = HERE / "engine" / "target" / "release" / "firecrust"


def generate_synthetic_corpus(corpus_dir: Path, n_pages: int = 1478) -> int:
    corpus_dir.mkdir(parents=True, exist_ok=True)
    total_bytes = 0
    for i in range(n_pages):
        rows = "".join(
            f"<tr><td>M{i}-{r}</td><td>Metric {r}</td><td>{(i * 17 + r * 31) % 1000}</td></tr>"
            for r in range(6)
        )
        items = "".join(
            f"<li>Check item {k} with <a href=\"https://docs.example.org/p/{i}/k/{k}\">reference {k}</a> &amp; hash</li>"
            for k in range(8)
        )
        html = (
            f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>Synthetic Doc Page {i}</title>"
            f"<style>.nav{{display:none}}</style><script>var s={i};</script></head>"
            f"<body><h1>FireCrust Synthetic Benchmark Document {i}</h1>"
            f"<p>Deterministic page {i} for reproducible clean-room throughput and citation-span measurement.</p>"
            f"<h2>Section A</h2><ul>{items}</ul>"
            f"<h2>Section B</h2><pre><code>fn check_{i}(x: u64) -&gt; bool {{ x &lt;= {i + 1000} }}</code></pre>"
            f"<table><thead><tr><th>ID</th><th>Name</th><th>Value</th></tr></thead><tbody>{rows}</tbody></table>"
            f"<blockquote>Page {i} is synthetic untrusted test data.</blockquote>"
            f"</body></html>\n"
        )
        p = corpus_dir / f"page_{i:04d}.html"
        data = html.encode("utf-8")
        p.write_bytes(data)
        total_bytes += len(data)
    return total_bytes


def measure_cold_cli(fixture: Path, runs: int = 10):
    times_ms = []
    for _ in range(runs):
        t0 = time.perf_counter()
        subprocess.run([str(BIN), "extract", "--fixture", str(fixture), "--format", "markdown"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    times_ms.sort()
    return {
        "runs": runs,
        "min_ms": round(times_ms[0], 3),
        "p50_ms": round(statistics.median(times_ms), 3),
        "p95_ms": round(times_ms[int(0.95 * (runs - 1))], 3),
        "max_ms": round(times_ms[-1], 3),
    }


def measure_with_rss(cmd):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate()
    if p.returncode != 0:
        raise RuntimeError(f"bench failed ({p.returncode}): {err}")
    # Also measure isolated child peak RSS via os.wait4
    p2 = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, rusage = os.wait4(p2.pid, 0)
    if not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
        raise RuntimeError("rss measurement run failed")
    return json.loads(out), int(rusage.ru_maxrss)


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/workspace/firecrust-2026-12-30/bench_results.json")
    bin_bytes = BIN.read_bytes()
    bin_sha = hashlib.sha256(bin_bytes).hexdigest()

    stripped_path = Path("/workspace/firecrust-2026-12-30/firecrust-stripped")
    shutil.copy2(BIN, stripped_path)
    subprocess.run(["strip", str(stripped_path)], check=True)
    stripped_size = stripped_path.stat().st_size

    cold = measure_cold_cli(HERE / "fixtures" / "article.html", runs=10)

    with tempfile.TemporaryDirectory(prefix="firecrust_bench_") as td:
        corpus = Path(td) / "corpus"
        corpus_bytes = generate_synthetic_corpus(corpus, n_pages=1478)
        b1, rss1 = measure_with_rss([str(BIN), "bench", "--corpus-dir", str(corpus), "--workers", "1", "--runs", "5"])
        b8, rss8 = measure_with_rss([str(BIN), "bench", "--corpus-dir", str(corpus), "--workers", "8", "--runs", "5"])

    result = {
        "schema": "crust/firecrust/benchmark/v1",
        "host": {
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "binary": {
            "unstripped_bytes": len(bin_bytes),
            "stripped_bytes": stripped_size,
            "unstripped_sha256": bin_sha,
        },
        "cold_cli_extract_article": cold,
        "synthetic_corpus": {
            "pages": 1478,
            "total_html_bytes": corpus_bytes,
            "note": "Original redistributable synthetic HTML corpus (~1.7 KB/page); includes UTF-8 decode + SHA-256 + HTML->Markdown + checked citation spans per page",
        },
        "offline_1_worker": {**b1, "peak_rss_kib": rss1},
        "offline_8_workers": {**b8, "peak_rss_kib": rss8},
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
