import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import fragfrontier as f


def test_free_per_node() -> None:
    cap = {"a": 4, "b": 4}
    used = {"a": 2, "b": 2}
    assert f.free_per_node(cap, used) == {"a": 2, "b": 2}


def test_free_per_node_missing_used_is_zero() -> None:
    assert f.free_per_node({"a": 4, "b": 4}, {"a": 4}) == {"a": 0, "b": 4}


def test_pool_free() -> None:
    assert f.pool_free({"a": 2, "b": 2}) == 4
    assert f.pool_free({"a": 0, "b": 4}) == 4


def test_max_node_free() -> None:
    assert f.max_node_free({"a": 2, "b": 2}) == 2
    assert f.max_node_free({"a": 0, "b": 4}) == 4


def test_largest_scheduled() -> None:
    assert f.largest_scheduled({2: "Running", 3: "Pending", 4: "Pending"}) == 2
    assert f.largest_scheduled({2: "Running", 3: "Running", 4: "Running"}) == 4
    assert f.largest_scheduled({2: "Pending"}) == 0


def test_frontier_is_max_node() -> None:
    assert f.frontier_is_max_node(2, {"a": 2, "b": 2}) is True
    assert f.frontier_is_max_node(4, {"a": 0, "b": 4}) is True
    assert f.frontier_is_max_node(4, {"a": 2, "b": 2}) is False
