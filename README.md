# fragfrontier

**GPU external fragmentation is a permanent scheduling wall: with the same free-GPU
total, a large job schedules when the free GPUs sit on one node but is Pending forever
when they are split across nodes -- and the default scheduler neither prevents nor
repairs it.**

A multi-GPU request is indivisible: it must fit on a single node. So the largest job a
cluster can schedule is bounded by its *most-free node*, not by the free-GPU pool
total. This study drives a real two-node cluster (minikube `--nodes 2`, 4 GPUs each)
and measures that wall exactly, along with the fact that the default scheduler has no
way out of it -- it does not balance GPUs when placing pods, and it never migrates
running pods to consolidate free capacity.

## The GPU is a fake integer resource (disclosed)

GPUs here are not real. Each node advertises an integer extended resource
`example.com/gpu = 4` by patching its status; pods run a `pause` image and do no GPU
compute. This is deliberate and honest: **fragmentation is a property of indivisible
per-node bin-packing**, identical for `example.com/gpu` and `nvidia.com/gpu`. No GPU
compute is measured or claimed; the findings are exact API-state counts. Small pods
are pinned to specific nodes (`nodeName`) to construct the two layouts -- exactly the
fragmented states that arise in production from pod churn, node additions, and mixed
job sizes over time.

## Findings (two nodes, 4 GPUs each, 8 total)

| # | Scenario | Result |
|---|----------|--------|
| P1 | Fragmented: 2 GPUs used per node (**4 free**, split 2+2) | 4-GPU pod **Pending** (insufficient GPU on every node), **stable** -- a permanent wall |
| P2 | Consolidated: 4 used on node A, node B empty (**same 4 free**, on one node) | 4-GPU pod **Runs** on node B |
| P3 | Fragmented layout, re-checked | 4-GPU pod still **Pending**, pinned small pods **unmoved** -- no defragmentation |
| P4 | Largest single-pod GPU request that schedules, per layout | Fragmented **2**, consolidated **4** -- the frontier is the most-free node, not the pool |

**The headline (P4):** the schedulable frontier is the most-free *node*, not the
pool. With 4 GPUs free either way, the largest job that fits collapses from 4
(consolidated) to 2 (fragmented) -- fragmentation halves the largest schedulable job
at a fixed free total. P1 and P2 are the same 4 free GPUs with opposite outcomes, so
placement, not capacity, is decisive; P3 shows the wall is permanent because the
default scheduler never defragments (rescheduling lives in the out-of-tree
descheduler).

**Disclosed control -- the scheduler is GPU-placement-blind.** The default scheduler
does not score on the GPU resource, so it neither creates nor prevents fragmentation
by GPU-aware logic. When we let it place a batch of four 1-GPU pods naturally, it
packed all four onto one node (0/4 split, not GPU-balanced) -- placement is a side
effect of CPU/memory/image scoring, not a GPU policy. Fragmentation in the wild comes
from real churn, which is why this study constructs the fragmented layout directly to
measure its consequence.

## Reproduce

Requires a running two-node minikube cluster (`minikube start --nodes 2`) with
`kubectl` pointed at it.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tools/run_bench.py     # drives the cluster, writes results/runs.jsonl
./reproduce.sh                          # analyze + independent verify from the recorded run
```

`tools/run_bench.py` discovers the node names at run time, patches each node's GPU
capacity, and builds the two layouts by pinning small pods. `tools/verify.py`
re-derives every prediction from the recorded free-per-node counts and probe phases
with its own arithmetic (it shares no code with `src/` or `analyze.py`) and exits
non-zero on any mismatch.

## Layout

- `PREREG.md` -- predictions, committed before the run.
- `src/fragfrontier.py` -- pure helpers (free-per-node, pool vs most-free node,
  largest-scheduled, frontier predicate).
- `tools/run_bench.py` -- drives the real cluster, records `results/runs.jsonl`.
- `tools/analyze.py` -- emits the frontier.
- `tools/verify.py` -- independent recompute of all four predictions.
- `tests/` -- unit tests for the pure helpers.
- `scripts/gate.sh` -- ruff, mypy `--strict`, pytest, ASCII, leak scan, verify.
- `REVIEW.md` -- pre-ship review notes.

## License

MIT.
