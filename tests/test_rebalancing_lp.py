"""Unit tests for the LP-based optimal branch rebalancing solver."""

from __future__ import annotations

from libflow.ai.rebalancer import solve_optimal_rebalance_lp


def test_solve_optimal_rebalance_lp_balanced() -> None:
    supply = [5, 3]
    demand = [4, 4]
    cost_matrix = [
        [1.0, 10.0],
        [10.0, 2.0],
    ]
    res = solve_optimal_rebalance_lp(supply, demand, cost_matrix)
    assert res["status"] == 0
    assert res["shortages"] == [0.0, 0.0]
    # Branch 0 -> Dest 0 (4 units @ 1.0), Branch 1 -> Dest 1 (3 units @ 2.0), Branch 0 -> Dest 1 (1 unit @ 10.0)
    assert res["total_cost"] == 20.0


def test_solve_optimal_rebalance_lp_with_shortage_and_empty() -> None:
    res_empty = solve_optimal_rebalance_lp([], [2], [])
    assert res_empty["shortages"] == [2]

    res = solve_optimal_rebalance_lp([1], [3], [[1.0]], shortage_penalty=50.0)
    assert res["flows"] == [[1.0]]
    assert res["shortages"] == [2.0]
    assert res["total_cost"] == 101.0
