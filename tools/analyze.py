"""Analyze results/runs.jsonl: the fragfrontier probes. Writes
bench_results/frontier.md."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load() -> dict[str, dict[str, Any]]:
    path = Path(__file__).resolve().parent.parent / "results" / "runs.jsonl"
    return {r["scenario"]: r for r in (json.loads(x) for x in open(path) if x.strip())}


def main() -> int:
    r = load()
    w = r["frag_wall"]
    c = r["consolidated_fits"]
    d = r["no_defrag"]
    fr = r["frontier"]
    ctl = r["natural_placement_control"]

    lines = [
        "# fragfrontier frontier (regenerate with tools/analyze.py)",
        "#",
        "# Two-node cluster, G=4 fake GPUs per node. Exact API-state facts.",
        "",
        f"frag_wall free_per_node {w['free_per_node']} pool_free {w['pool_free']} "
        f"big_phase {w['big_phase']} stable {w['stable']} "
        f"observation_secs {w['observation_secs']} unsched_reason {w['unsched_reason']}",
        f"consolidated_fits free_per_node {c['free_per_node']} pool_free {c['pool_free']} "
        f"big_phase {c['big_phase']} big_node {c['big_node']}",
        f"no_defrag big_phase_final {d['big_phase_final']} "
        f"observation_secs {d['observation_secs']} layout_intact {d['layout_intact']}",
        f"frontier frag_largest {fr['frag_largest']} frag_sizes {fr['frag_sizes']} "
        f"cons_largest {fr['cons_largest']} cons_sizes {fr['cons_sizes']}",
        f"natural_placement_control distribution {ctl['distribution']} "
        f"gpu_balanced {ctl['gpu_balanced']}",
    ]

    out = Path(__file__).resolve().parent.parent / "bench_results" / "frontier.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
