# Pre-ship review: fragfrontier

Reviewed against PREREG.md and the factory rigor bar before publish.

## Findings (all held)

- **P1** frag_wall: with 4 GPUs free but split 2+2 across the two nodes, a 4-GPU pod
  is Pending with the recorded PodScheduled reason `Unschedulable` and message
  containing `Insufficient example.com/gpu` (verify.py asserts this), and it stays
  Pending across all samples of a ~30s observation window. No single node has 4 free,
  and the request is indivisible.
- **P2** consolidated_fits: with the same 4 GPUs free but all on one node (4 used on
  A, B empty), the 4-GPU pod Runs on node B. Same free-GPU total as P1, opposite
  outcome -- placement, not capacity, is decisive.
- **P3** no_defrag: the 4-GPU pod is still Pending at the end of the ~30s window and
  the pinned layout is intact (the scheduler produced no consolidation). Permanence is
  an architectural fact, not an extrapolation from 30s: the kube-scheduler only binds
  Pending pods and never migrates Running ones, so it cannot consolidate the split
  free GPUs; rescheduling is the out-of-tree descheduler.
- **P4** frontier (headline): the largest single-pod GPU request that schedules
  equals the most-free node -- 2 in the fragmented layout (below the 4-GPU free pool
  total), 4 in the consolidated layout. Fragmentation halves the largest schedulable
  job at a fixed free total.

## Honesty / disclosure

- The GPU is a fake integer extended resource (node-status patch, pause pods, no GPU
  compute). Disclosed in README and PREREG. Fragmentation is a property of indivisible
  per-node bin-packing, identical for `example.com/gpu` and `nvidia.com/gpu`.
- The small-pod layouts are constructed via `nodeName` pinning; this is disclosed as
  deliberate construction of the fragmented state (which in production arises from
  churn). The load-bearing claim is the CONSEQUENCE of fragmentation and the
  scheduler's lack of defragmentation, both real.
- Recorded control (natural_placement_control): the default scheduler packed a batch
  of four 1-GPU pods 0/4 onto one node -- it is GPU-placement-blind, not
  GPU-balancing. This is disclosed so the study does NOT claim "the scheduler spreads
  and thereby fragments"; it claims the scheduler is indifferent to GPU placement and
  offers no defragmentation, so fragmentation (however it arises) is a permanent wall.
- All results are exact API-state counts, not timings -- deterministic.

## Verification

- `tools/verify.py` shares no code with `src/` or `analyze.py`; it re-reads
  `results/runs.jsonl` and re-derives every prediction (free-per-node sums, most-free
  node, largest running probe size, and the fragmented-frontier-below-pool check) with
  its own arithmetic. Exits non-zero on mismatch. VERIFY OK.
- Gate green: ruff, mypy --strict, pytest (6), pure-ASCII, no env leak, verify.

## Pre-ship review fixes applied

Two honesty-of-evidence items from the review were fixed (no falsification, no
numbers changed):
1. P1/P3 originally called the wall "permanent" on ~6s of observation and P3's
   "small pods unmoved" was a millisecond-window comparison of pinned (a priori
   immovable) pods -- carrying no evidence. Fixed: the big pod's phase is now sampled
   across a ~30s window (all Pending recorded), and P3 is rescoped to "still Pending
   at end of window + layout intact," with permanence attributed explicitly to the
   architectural fact (no in-tree rescheduling), not to the 30s.
2. The "insufficient GPU on every node" reason was asserted but never recorded. Fixed:
   the runner now captures the PodScheduled condition reason/message, and verify.py
   asserts the message contains `Insufficient` and `example.com/gpu`.

## Verdict

SHIP. All four pre-registered predictions held; the headline (P4, the schedulable
frontier is the most-free node not the pool) is a clean, deterministic contrast at a
fixed free-GPU total, with the GPU-blindness of the default scheduler disclosed as a
control so no claim is overstated.
