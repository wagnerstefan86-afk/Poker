import math


def round_half_up(x: float) -> int:
    """Kaufmännische Rundung – round half up (not Python's banker's rounding)."""
    return math.floor(x + 0.5)


def calc_k(n_results: int) -> int:
    """Number of best results to count: best 75 %, rounded half-up."""
    if n_results == 0:
        return 0
    return max(1, round_half_up(0.75 * n_results))


def calc_points(placement: int, n_real: int) -> tuple[int, int, int]:
    """
    Returns (grundpunkte, bonus, gesamt).
    placement: 1 = Sieger.
    n_real: real players in the scoring unit (ghosts excluded).
    """
    grundpunkte = n_real - placement + 1
    if placement == 1:
        bonus = 3
    elif placement == 2:
        bonus = 2
    elif placement == 3:
        bonus = 1
    else:
        bonus = 0
    return grundpunkte, bonus, grundpunkte + bonus


def season_score(results: list[int]) -> int:
    """Sum of the best k results (k = 75 % of total, rounded half-up)."""
    if not results:
        return 0
    k = calc_k(len(results))
    return sum(sorted(results, reverse=True)[:k])
