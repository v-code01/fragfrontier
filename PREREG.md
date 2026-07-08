# Pre-registration: fragfrontier

Committed to git BEFORE the benchmark is run. Not edited afterward.

## What is measured

On a real TWO-node Kubernetes cluster (minikube, `--nodes 2`), GPUs are a fake integer
extended resource `example.com/gpu` advertised by patching each node's status (G = 4
per node, 8 total). Pods run a pause image (no GPU compute). The study measures GPU
EXTERNAL FRAGMENTATION: a multi-GPU request is indivisible and must fit on a single
node, so the largest job that can schedule is bounded by the most-free node, not by
the free-GPU pool total -- and the default scheduler neither prevents fragmentation
(it does not score on the GPU resource) nor repairs it (it never migrates running
pods to consolidate).

Small pods are pinned to specific nodes (`nodeName`) to construct exact cluster
layouts; the large probe pod is left to the scheduler. Node names are discovered at
run time (not hard-coded). Four scenarios, each an exact API-state fact:

- **P1 frag_wall.** Fragmented layout: 2 GPUs used on each node (4 free total, 2 free
  per node). Create a 4-GPU pod; record its phase and re-check for stability.
- **P2 consolidated_fits.** Consolidated layout: 4 GPUs used on node A, node B empty
  (same 4 free total, all on one node). Create a 4-GPU pod; record its phase and node.
- **P3 no_defrag.** In the fragmented layout, re-check the Pending 4-GPU pod after a
  delay and confirm the pinned small pods have not moved -- the scheduler does not
  defragment.
- **P4 frontier.** In each layout, probe single-pod GPU requests of size 2, 3, 4 and
  record the largest that schedules.

## Predictions

**P1 - fragmentation is a hard wall.** With 4 GPUs free but split 2+2 across nodes, a
4-GPU pod stays Pending (Unschedulable, insufficient GPU on every node) and the state
is stable. *Falsifier:* it schedules.

**P2 - consolidation fits.** With the same 4 GPUs free but all on one node, the 4-GPU
pod schedules and Runs on the empty node. *Falsifier:* it stays Pending. (P1 and P2
together: identical free-GPU total, opposite outcome, so placement -- not capacity --
is decisive.)

**P3 - no defragmentation.** In the fragmented layout the 4-GPU pod remains Pending on
re-check and no pinned small pod is migrated to consolidate free GPUs -- the default
scheduler has no rescheduling. *Falsifier:* the pod later schedules, or a small pod
moves nodes.

**P4 - the schedulable frontier is the most-free node, not the pool (headline).** The
largest single-pod GPU request that schedules equals the maximum free GPUs on any one
node: 2 in the fragmented layout (< 4 free total), 4 in the consolidated layout.
*Falsifier:* a request larger than the most-free node schedules, or the fragmented
frontier reaches the pool total.

## Commitment

P4 (the largest schedulable job is bounded by the most-free node, so fragmentation
halves it -- 2 vs 4 -- at a fixed 4-GPU free total) is the headline; P1/P2 establish
the wall, P3 that it is permanent. As a disclosed control we also record the default
scheduler's natural placement of a batch of small GPU pods, to show it is
GPU-placement-blind (it does not GPU-balance). The fake GPU is an integer extended
resource; fragmentation is a property of indivisible per-node bin-packing, identical
for `example.com/gpu` and `nvidia.com/gpu`. Results are reported as-is, including any
falsified prediction.
