"""Critical test cases from spec section 7."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.core.scoring import calc_k, calc_points, round_half_up, season_score
from app.core.seating import calc_table_distribution, find_mtt_balance_move


# ── round_half_up ─────────────────────────────────────────────────────────────

def test_round_half_up_basic():
    assert round_half_up(7.5) == 8    # spec: 10 → k=8
    assert round_half_up(1.5) == 2    # spec: 2 → k=2
    assert round_half_up(0.75) == 1   # spec: 1 → k=1
    assert round_half_up(2.25) == 2   # spec: 3 → k=2
    assert round_half_up(3.0) == 3    # spec: 4 → k=3


# ── calc_k (test case 7) ──────────────────────────────────────────────────────

def test_calc_k_spec_cases():
    assert calc_k(10) == 8   # 7.5 → 8
    assert calc_k(4) == 3    # 3.0 → 3
    assert calc_k(3) == 2    # 2.25 → 2
    assert calc_k(2) == 2    # 1.5 → 2
    assert calc_k(1) == 1    # 0.75 → 1


# ── calc_points ───────────────────────────────────────────────────────────────

def test_calc_points_winner_10():
    gp, b, total = calc_points(1, 10)
    assert gp == 10
    assert b == 3
    assert total == 13


def test_calc_points_last_10():
    gp, b, total = calc_points(10, 10)
    assert gp == 1
    assert b == 0
    assert total == 1


def test_calc_points_second():
    _, _, total = calc_points(2, 10)
    assert total == 11  # 9 + 2


def test_calc_points_third():
    _, _, total = calc_points(3, 10)
    assert total == 9  # 8 + 1


# ── Test case 1: Ghost lowers N ───────────────────────────────────────────────

def test_ghost_lowers_n():
    # 7 seats = 6 real + 1 ghost; ghost removed → N=6
    # Early eliminated real player = place 6
    _, _, total_last = calc_points(6, 6)
    assert total_last == 1  # grundpunkte=1, bonus=0

    # Winner
    _, _, total_win = calc_points(1, 6)
    assert total_win == 9  # 6 + 3


# ── Test case 2: Ghost claimed → N=7 ─────────────────────────────────────────

def test_ghost_claimed_n7():
    _, _, total = calc_points(1, 7)
    assert total == 10  # 7 + 3


# ── Test case 3: Table distribution ──────────────────────────────────────────

def test_table_distribution_20():
    assert calc_table_distribution(20) == [10, 10]


def test_table_distribution_22():
    assert calc_table_distribution(22) == [8, 7, 7]


def test_table_distribution_41():
    assert calc_table_distribution(41) == [9, 8, 8, 8, 8]


def test_table_distribution_single():
    assert calc_table_distribution(5) == [5]
    assert calc_table_distribution(10) == [10]
    assert calc_table_distribution(11) == [6, 5]


# ── Test cases 4 & 5: MTT balance ────────────────────────────────────────────

def test_mtt_balance_clear():
    # 8/7/6 → source must be the 8-player table
    counts = {1: 8, 2: 7, 3: 6}
    src, tgt = find_mtt_balance_move(counts)
    assert src == 1   # only table with 8
    assert tgt == 3   # only table with 6


def test_mtt_balance_ambiguous():
    # 8/8/6 → source is one of the two 8-player tables (random)
    counts = {1: 8, 2: 8, 3: 6}
    results = set()
    for _ in range(50):
        src, tgt = find_mtt_balance_move(counts)
        assert src in (1, 2)
        assert tgt == 3
        results.add(src)
    assert results == {1, 2}  # both tables must appear eventually


def test_mtt_balance_already_balanced():
    assert find_mtt_balance_move({1: 8, 2: 7}) is None
    assert find_mtt_balance_move({1: 8, 2: 8}) is None


# ── Test case 6: 75 % live season scoring ────────────────────────────────────

def test_season_score_3_results():
    assert season_score([9, 5, 1]) == 14   # k=2, best 2: 9+5


def test_season_score_4_results():
    assert season_score([9, 5, 1, 7]) == 21  # k=3, best 3: 9+7+5
