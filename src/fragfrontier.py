"""Pure helpers for the fragfrontier study: compute free GPUs per node, the pool
total, the most-free single node, the largest scheduled pod size, and the frontier
predicate (largest schedulable == most-free node). No I/O."""
from __future__ import annotations


def free_per_node(capacity: dict[str, int], used: dict[str, int]) -> dict[str, int]:
    """Free GPUs per node = capacity - used (missing used counts as 0)."""
    return {node: cap - used.get(node, 0) for node, cap in capacity.items()}


def pool_free(free: dict[str, int]) -> int:
    """Total free GPUs across all nodes."""
    return sum(free.values())


def max_node_free(free: dict[str, int]) -> int:
    """Free GPUs on the most-free single node (0 if there are no nodes)."""
    return max(free.values(), default=0)


def largest_scheduled(size_phase: dict[int, str]) -> int:
    """Largest pod size whose phase is Running (0 if none scheduled)."""
    scheduled = [size for size, phase in size_phase.items() if phase == "Running"]
    return max(scheduled, default=0)


def frontier_is_max_node(largest: int, free: dict[str, int]) -> bool:
    """Whether the largest schedulable pod equals the most-free node's free GPUs."""
    return largest == max_node_free(free)
