"""Drive a real TWO-node Kubernetes cluster to show GPU external fragmentation is a
permanent scheduling wall: with the same free-GPU total, a large pod schedules when
the free GPUs are consolidated on one node but is permanently Pending when they are
split across nodes, and the default scheduler never defragments. Advertises a fake
integer GPU per node and records exact API-state counts. Writes results/runs.jsonl.

kubectl uses the current context/namespace; node names are discovered at run time.
Requires a cluster with at least two schedulable nodes.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import fragfrontier as f  # noqa: E402

GPU = "example.com/gpu"
G = 4
ROOT = Path(__file__).resolve().parent.parent


def kubectl(args: list[str], stdin: str | None = None, timeout: int = 60,
            check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["kubectl", *args], input=stdin, capture_output=True,
                          text=True, timeout=timeout, check=check)


def pod_yaml(name: str, gpus: int, node: str | None = None) -> str:
    nn = f"\n  nodeName: {node}" if node else ""
    return (
        f"apiVersion: v1\nkind: Pod\nmetadata:\n  name: {name}\n  labels: {{app: fr}}\n"
        f"spec:{nn}\n  containers:\n  - name: c\n    image: registry.k8s.io/pause:3.9\n"
        f"    resources:\n      requests: {{{GPU}: \"{gpus}\"}}\n"
        f"      limits: {{{GPU}: \"{gpus}\"}}\n")


def worker_nodes() -> list[str]:
    out = kubectl(["get", "nodes", "-o", "jsonpath={.items[*].metadata.name}"]).stdout
    return out.split()


def phase(name: str) -> str:
    p = kubectl(["get", "pod", name, "-o", "jsonpath={.status.phase}"], check=False)
    return p.stdout.strip() if p.returncode == 0 else "Gone"


def node_of(name: str) -> str:
    p = kubectl(["get", "pod", name, "-o", "jsonpath={.spec.nodeName}"], check=False)
    return p.stdout.strip() if p.returncode == 0 else ""


def unsched(name: str) -> tuple[str, str]:
    """The PodScheduled condition reason and message (why the scheduler could not
    place the pod)."""
    r = kubectl(["get", "pod", name, "-o",
                 "jsonpath={.status.conditions[?(@.type=='PodScheduled')].reason}"], check=False)
    m = kubectl(["get", "pod", name, "-o",
                 "jsonpath={.status.conditions[?(@.type=='PodScheduled')].message}"], check=False)
    return r.stdout.strip(), m.stdout.strip()


def wait_running(name: str, timeout: int = 20) -> None:
    for _ in range(timeout):
        if phase(name) == "Running":
            return
        time.sleep(1)


def clean() -> None:
    kubectl(["delete", "pods", "-l", "app=fr", "--wait=true", "--timeout=60s"],
            timeout=90, check=False)
    for _ in range(30):
        got = kubectl(["get", "pods", "-l", "app=fr", "-o",
                       "jsonpath={.items[*].metadata.name}"]).stdout.strip()
        if not got:
            break
        time.sleep(1)


def probe_size(gpus: int, name: str) -> str:
    kubectl(["create", "-f", "-"], stdin=pod_yaml(name, gpus))
    time.sleep(5)
    return phase(name)


def main() -> int:
    nodes = worker_nodes()
    if len(nodes) < 2:
        print(f"ERROR: need >=2 nodes, found {nodes}", file=sys.stderr)
        return 1
    na, nb = nodes[0], nodes[1]
    for n in (na, nb):
        kubectl(["patch", "node", n, "--subresource=status", "--type=json",
                 "-p", f'[{{"op":"add","path":"/status/capacity/example.com~1gpu","value":"{G}"}}]'])
    capacity = {na: G, nb: G}
    rows: list[dict[str, Any]] = []

    # --- P1: fragmented layout is a hard wall ---
    clean()
    kubectl(["create", "-f", "-"], stdin=pod_yaml("f1", 2, na))
    kubectl(["create", "-f", "-"], stdin=pod_yaml("f2", 2, nb))
    wait_running("f1")
    wait_running("f2")
    frag_used = {na: 2, nb: 2}
    frag_free = f.free_per_node(capacity, frag_used)
    kubectl(["create", "-f", "-"], stdin=pod_yaml("big", 4))
    time.sleep(6)
    # sample the phase across an extended (~30s) observation window
    big_samples = [phase("big")]
    for _ in range(4):
        time.sleep(6)
        big_samples.append(phase("big"))
    reason, message = unsched("big")
    big_stable = all(p == big_samples[0] for p in big_samples)
    rows.append({"scenario": "frag_wall", "free_per_node": frag_free,
                 "pool_free": f.pool_free(frag_free), "big_phase": big_samples[0],
                 "phase_samples": big_samples, "observation_secs": 30,
                 "stable": big_stable, "unsched_reason": reason,
                 "unsched_message": message})
    print(f"  P1 frag_wall: free_per_node={frag_free} pool_free={f.pool_free(frag_free)} "
          f"big={big_samples[0]} stable={big_stable} reason={reason}")

    # --- P3: no defragmentation. Empirically the 4-GPU pod stays Pending across the
    # whole observation window while the pinned layout is intact; architecturally the
    # kube-scheduler only binds Pending pods and never migrates Running ones, so it
    # cannot consolidate the 2+2 free GPUs (rescheduling is the out-of-tree
    # descheduler). The pinned small pods staying put confirms the layout held.
    layout_intact = node_of("f1") == na and node_of("f2") == nb
    rows.append({"scenario": "no_defrag", "big_phase_final": big_samples[-1],
                 "observation_secs": 30, "layout_intact": layout_intact})
    print(f"  P3 no_defrag: big_final={big_samples[-1]} layout_intact={layout_intact}")
    clean()

    # --- P2: consolidated layout fits ---
    kubectl(["create", "-f", "-"], stdin=pod_yaml("c1", 2, na))
    kubectl(["create", "-f", "-"], stdin=pod_yaml("c2", 2, na))
    wait_running("c1")
    wait_running("c2")
    cons_used = {na: 4, nb: 0}
    cons_free = f.free_per_node(capacity, cons_used)
    kubectl(["create", "-f", "-"], stdin=pod_yaml("big2", 4))
    wait_running("big2")
    rows.append({"scenario": "consolidated_fits", "free_per_node": cons_free,
                 "pool_free": f.pool_free(cons_free), "big_phase": phase("big2"),
                 "big_node": node_of("big2")})
    print(f"  P2 consolidated_fits: free_per_node={cons_free} "
          f"pool_free={f.pool_free(cons_free)} big={phase('big2')} node={node_of('big2')}")
    clean()

    # --- P4: schedulable frontier per layout ---
    # fragmented: rebuild 2+2, probe sizes 2/3/4
    kubectl(["create", "-f", "-"], stdin=pod_yaml("g1", 2, na))
    kubectl(["create", "-f", "-"], stdin=pod_yaml("g2", 2, nb))
    wait_running("g1")
    wait_running("g2")
    frag_sizes: dict[int, str] = {}
    for s in (2, 3, 4):
        frag_sizes[s] = probe_size(s, f"p{s}")
        kubectl(["delete", "pod", f"p{s}", "--wait=true", "--timeout=30s"], check=False)
    clean()
    # consolidated: 4 on na, nb empty, probe sizes 2/3/4 (land on nb)
    kubectl(["create", "-f", "-"], stdin=pod_yaml("h1", 2, na))
    kubectl(["create", "-f", "-"], stdin=pod_yaml("h2", 2, na))
    wait_running("h1")
    wait_running("h2")
    cons_sizes: dict[int, str] = {}
    for s in (2, 3, 4):
        cons_sizes[s] = probe_size(s, f"q{s}")
        kubectl(["delete", "pod", f"q{s}", "--wait=true", "--timeout=30s"], check=False)
    clean()
    frag_largest = f.largest_scheduled(frag_sizes)
    cons_largest = f.largest_scheduled(cons_sizes)
    rows.append({"scenario": "frontier",
                 "frag_free_per_node": frag_free, "frag_sizes": frag_sizes,
                 "frag_largest": frag_largest,
                 "frag_frontier_is_max_node": f.frontier_is_max_node(frag_largest, frag_free),
                 "cons_free_per_node": cons_free, "cons_sizes": cons_sizes,
                 "cons_largest": cons_largest,
                 "cons_frontier_is_max_node": f.frontier_is_max_node(cons_largest, cons_free)})
    print(f"  P4 frontier: frag sizes={frag_sizes} largest={frag_largest} | "
          f"cons sizes={cons_sizes} largest={cons_largest}")

    # --- control: natural placement is GPU-blind (disclosed) ---
    for i in range(4):
        kubectl(["create", "-f", "-"], stdin=pod_yaml(f"nat{i}", 1))
        time.sleep(2)
    time.sleep(4)
    nat_dist: dict[str, int] = {na: 0, nb: 0}
    for i in range(4):
        nd = node_of(f"nat{i}")
        if nd in nat_dist:
            nat_dist[nd] += 1
    rows.append({"scenario": "natural_placement_control", "distribution": nat_dist,
                 "gpu_balanced": nat_dist.get(na) == nat_dist.get(nb)})
    print(f"  control natural_placement: distribution={nat_dist} "
          f"(GPU-balanced={nat_dist.get(na) == nat_dist.get(nb)})")
    clean()

    out = ROOT / "results" / "runs.jsonl"
    with open(out, "w") as file:
        for row in rows:
            file.write(json.dumps(row) + "\n")
    print(f"wrote {len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
