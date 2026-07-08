"""Independent verification of the fragfrontier findings, sharing no code with src or
analyze.py. Re-reads results/runs.jsonl and re-derives every prediction with its own
arithmetic:

  P1  frag_wall: fragmented (4 free, split 2+2) -> 4-GPU pod Pending, stable.
  P2  consolidated_fits: same 4 free on one node -> 4-GPU pod Running.
  P3  no_defrag: fragmented big pod stays Pending, pinned small pods unmoved.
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
    p1 = (sum(wfree.values()) == 4 and len(wfree) == 2 and all(v < 4 for v in wfree.values())
          and w["big_phase"] == "Pending" and w["stable"] is True)
    print(f"  [P1] fragmented free={wfree} pool={sum(wfree.values())} big={w['big_phase']} "
          f"stable={w['stable']} = {p1}")
    ok = ok and p1

    c = r["consolidated_fits"]
    cfree = {k: int(v) for k, v in c["free_per_node"].items()}
    p2 = (sum(cfree.values()) == 4 and most_free(cfree) == 4 and c["big_phase"] == "Running")
    print(f"  [P2] consolidated free={cfree} pool={sum(cfree.values())} big={c['big_phase']} "
          f"node={c['big_node']} = {p2}")
    ok = ok and p2

    d = r["no_defrag"]
    p3 = d["big_phase"] == "Pending" and d["small_unmoved"] is True
    print(f"  [P3] big={d['big_phase']} small_unmoved={d['small_unmoved']} = {p3}")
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
