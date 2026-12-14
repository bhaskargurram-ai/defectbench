"""Task T4 helpers: re-score a leaderboard after removing defective tasks.

Standard library only. Excluding a defective task is a conservative correction:
it removes the task from numerator and denominator. Re-running corrected tests
on the submitted patches is the stronger correction and needs the containers.
"""
from __future__ import annotations


def scores(resolved: dict[str, set[str]], universe: set[str], exclude: set[str] = frozenset()) -> dict[str, float]:
    kept = universe - set(exclude)
    if not kept:
        raise ValueError("no tasks left after exclusion")
    return {name: 100.0 * len(r & kept) / len(kept) for name, r in resolved.items()}


def ranks(score: dict[str, float]) -> dict[str, float]:
    """Competition-style average ranks, 1 = best; ties share the mean rank."""
    order = sorted(score, key=lambda k: -score[k])
    out: dict[str, float] = {}
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and score[order[j + 1]] == score[order[i]]:
            j += 1
        mean_rank = (i + j) / 2 + 1
        for k in order[i : j + 1]:
            out[k] = mean_rank
        i = j + 1
    return out


def kendall_tau_b(x: list[float], y: list[float]) -> float:
    """Kendall's tau-b, O(n^2); fine for leaderboards of a few hundred rows."""
    n = len(x)
    if n != len(y) or n < 2:
        raise ValueError("need two equal-length sequences of at least 2 values")
    conc = disc = tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx, dy = x[i] - x[j], y[i] - y[j]
            if dx == 0 and dy == 0:
                continue
            if dx == 0:
                tx += 1
            elif dy == 0:
                ty += 1
            elif (dx > 0) == (dy > 0):
                conc += 1
            else:
                disc += 1
    denom = ((conc + disc + tx) * (conc + disc + ty)) ** 0.5
    return (conc - disc) / denom if denom else float("nan")
