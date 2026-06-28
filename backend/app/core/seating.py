import math
import random


def calc_table_distribution(n_players: int) -> list[int]:
    """
    Minimum number of tables (max 10 per table), sizes as equal as possible.
    Examples: 20 → [10,10], 22 → [8,7,7], 41 → [9,8,8,8,8].
    """
    if n_players == 0:
        return []
    n_tables = math.ceil(n_players / 10)
    base = n_players // n_tables
    remainder = n_players % n_tables
    return [base + 1 if i < remainder else base for i in range(n_tables)]


def assign_seats(player_ids: list[int], sizes: list[int]) -> list[list[tuple[int, int]]]:
    """
    Randomly assign player_ids to tables.
    Returns list of tables, each a list of (player_id, seat_number) tuples.
    """
    shuffled = player_ids.copy()
    random.shuffle(shuffled)
    tables: list[list[tuple[int, int]]] = []
    idx = 0
    for size in sizes:
        table = []
        for seat in range(1, size + 1):
            table.append((shuffled[idx], seat))
            idx += 1
        tables.append(table)
    return tables


def find_mtt_balance_move(table_counts: dict[int, int]) -> tuple[int, int] | None:
    """
    Returns (source_table_id, target_table_id) or None when balanced (max-min ≤ 1).
    Source: random choice among the largest tables.
    Target: the smallest table.
    """
    if not table_counts:
        return None
    min_size = min(table_counts.values())
    max_size = max(table_counts.values())
    if max_size - min_size <= 1:
        return None
    largest = [tid for tid, s in table_counts.items() if s == max_size]
    smallest_tid = min(table_counts, key=lambda t: table_counts[t])
    return random.choice(largest), smallest_tid
