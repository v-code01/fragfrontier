"""Independent verification of the fragfrontier findings, sharing no code with src or
analyze.py. Re-reads results/runs.jsonl and re-derives every prediction with its own
arithmetic:

  P1  frag_wall: fragmented (4 free, split 2+2) -> 4-GPU pod Pending across the whole
      observation window, with a recorded insufficient-GPU scheduling reason.
  P2  consolidated_fits: same 4 free on one node -> 4-GPU pod Running.
  P3  no_defrag: the 4-GPU pod is still Pending at the end of the window and the pinned
      layout is intact (the scheduler produced no consolidation).
  P4  frontier: largest schedulable == most-free node (2 fragmented, 4 consolidated),
      and the fragmented frontier is strictly below the pool free total.

Exit non-zero on mismatch.
"""
from __future__ import annotations

import json
import sys


def biggest_running(sizes: dict[str, str]) -> int:
    return max((int(s) for s, ph in sizes.items() if ph == "Running"), default=0)


def most_free(free: dict[str, int]) -> int:
    return max(free.values(), default=0)


def main() -> int:
    r = {x["scenario"]: x for x in
         (json.loads(line) for line in open("results/runs.jsonl") if line.strip())}
    ok = True

    w = r["frag_wall"]
    wfree = {k: int(v) for k, v in w["free_per_node"].items()}
    samples = list(w["phase_samples"])
    msg = str(w["unsched_message"]).lower()
    reason_ok = "insufficient" in msg and "example.com/gpu" in msg
    p1 = (sum(wfree.values()) == 4 and len(wfree) == 2 and all(v < 4 for v in wfree.values())
          and all(p == "Pending" for p in samples) and len(samples) >= 3 and reason_ok)
    print(f"  [P1] fragmented free={wfree} pool={sum(wfree.values())} "
          f"samples={samples} reason={w['unsched_reason']}/insufficient-gpu={reason_ok} = {p1}")
    ok = ok and p1

    c = r["consolidated_fits"]
    cfree = {k: int(v) for k, v in c["free_per_node"].items()}
    p2 = (sum(cfree.values()) == 4 and most_free(cfree) == 4 and c["big_phase"] == "Running")
    print(f"  [P2] consolidated free={cfree} pool={sum(cfree.values())} big={c['big_phase']} "
          f"node={c['big_node']} = {p2}")
    ok = ok and p2

    d = r["no_defrag"]
    p3 = d["big_phase_final"] == "Pending" and d["layout_intact"] is True
    print(f"  [P3] big_final={d['big_phase_final']} layout_intact={d['layout_intact']} = {p3}")
    ok = ok and p3

    fr = r["frontier"]
    frag_free = {k: int(v) for k, v in fr["frag_free_per_node"].items()}
    cons_free = {k: int(v) for k, v in fr["cons_free_per_node"].items()}
    frag_big = biggest_running(fr["frag_sizes"])
    cons_big = biggest_running(fr["cons_sizes"])
    p4 = (frag_big == most_free(frag_free) == 2 and cons_big == most_free(cons_free) == 4
          and frag_big < sum(frag_free.values()))
    print(f"  [P4] frag_largest={frag_big} (==most-free {most_free(frag_free)}, < pool "
          f"{sum(frag_free.values())}) | cons_largest={cons_big} (==most-free "
          f"{most_free(cons_free)}) = {p4}")
    ok = ok and p4

    if ok:
        print("VERIFY OK: with the same 4 free GPUs, a 4-GPU pod is permanently Pending when "
              "they are split 2+2 across nodes but Runs when consolidated on one node; the "
              "default scheduler never migrates the pinned pods to defragment; and the largest "
              "schedulable job equals the most-free node (2 fragmented vs 4 consolidated), not "
              "the pool total - recomputed independently.")
        return 0
    print("VERIFY FAILED", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
