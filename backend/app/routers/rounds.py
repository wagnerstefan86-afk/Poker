import random

from fastapi import APIRouter, HTTPException

from ..core.scoring import calc_points
from ..core.seating import assign_seats, calc_table_distribution, find_mtt_balance_move
from ..deps import CurrentUser, DB
from ..models import Entry, GameTable, Round, TournamentDay
from ..schemas import BalanceSuggestion, EntryOut, RoundOut, SeatingOut, TableOut

router = APIRouter(prefix="/api/rounds", tags=["rounds"])

# Valid status transitions
_TRANSITIONS = {
    "ANGELEGT": "CHECK_IN",
    "CHECK_IN": "SEATING",
    "SEATING": "LIVE",
    "LIVE": "ABGESCHLOSSEN",
}


# ── Round detail ──────────────────────────────────────────────────────────────

@router.get("/{round_id}", response_model=dict)
def get_round(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    return _round_detail(rnd, db)


# ── Status transitions ────────────────────────────────────────────────────────

@router.post("/{round_id}/open-checkin", response_model=RoundOut)
def open_checkin(round_id: int, db: DB, _: CurrentUser):
    return _advance_status(round_id, "ANGELEGT", "CHECK_IN", db)


@router.post("/{round_id}/seating", response_model=SeatingOut)
def create_seating(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    if rnd.status != "CHECK_IN":
        raise HTTPException(400, f"Round must be in CHECK_IN status (currently {rnd.status})")

    # Collect checked-in entries (real players + ghosts)
    eligible = [
        e for e in rnd.entries
        if e.status in ("REGISTERED", "GHOST_ACTIVE")
    ]
    if not eligible:
        raise HTTPException(400, "No players checked in")

    # Delete any existing tables and reassign
    for t in rnd.game_tables:
        db.delete(t)
    db.flush()

    sizes = calc_table_distribution(len(eligible))
    random.shuffle(eligible)

    tables_out = []
    idx = 0
    for i, size in enumerate(sizes):
        tbl = GameTable(round_id=round_id, nummer=i + 1)
        db.add(tbl)
        db.flush()  # get tbl.id
        for seat in range(1, size + 1):
            entry = eligible[idx]
            entry.game_table_id = tbl.id
            entry.sitz_nummer = seat
            idx += 1
        tables_out.append(tbl)

    rnd.status = "SEATING"
    db.commit()
    db.refresh(rnd)

    entries_out = [_entry_out(e) for e in rnd.entries if e.status in ("REGISTERED", "GHOST_ACTIVE")]
    return SeatingOut(
        tables=[TableOut(id=t.id, nummer=t.nummer, n_real=t.n_real) for t in tables_out],
        entries=entries_out,
    )


@router.post("/{round_id}/start", response_model=RoundOut)
def start_round(round_id: int, db: DB, _: CurrentUser):
    rnd = _advance_status(round_id, "SEATING", "LIVE", db)
    # Mark all REGISTERED entries as SEATED, GHOST_ACTIVE stays GHOST_ACTIVE
    for e in db.get(Round, round_id).entries:
        if e.status == "REGISTERED":
            e.status = "SEATED"
    db.commit()
    return rnd


@router.post("/{round_id}/finish", response_model=RoundOut)
def finish_round(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    if rnd.status != "LIVE":
        raise HTTPException(400, "Round must be LIVE to finish")

    day = db.get(TournamentDay, rnd.tournament_day_id)

    if day.typ == "SNG":
        _finish_sng(rnd, db)
    else:
        _finish_mtt(rnd, db)

    rnd.status = "ABGESCHLOSSEN"
    db.commit()
    db.refresh(rnd)
    return rnd


# ── Ghost cutoff (SNG only) ───────────────────────────────────────────────────

@router.post("/{round_id}/ghost-cutoff", response_model=dict)
def ghost_cutoff(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    if rnd.status != "LIVE":
        raise HTTPException(400, "Round must be LIVE for ghost cutoff")
    day = db.get(TournamentDay, rnd.tournament_day_id)
    if day.typ != "SNG":
        raise HTTPException(400, "Ghost cutoff only applies to SNG rounds")

    removed = 0
    for tbl in rnd.game_tables:
        # Remove unrescued ghosts
        for e in tbl.entries:
            if e.status == "GHOST_ACTIVE":
                e.status = "GHOST_REMOVED"
                removed += 1

        # Freeze N: real entries that are SEATED or FINISHED
        n_real = sum(
            1 for e in tbl.entries
            if not e.ist_ghost and e.status in ("SEATED", "FINISHED")
        )
        tbl.n_real = n_real

    db.commit()
    return {"removed_ghosts": removed, "tables_frozen": len(rnd.game_tables)}


# ── MTT table balance ─────────────────────────────────────────────────────────

@router.get("/{round_id}/balance", response_model=BalanceSuggestion)
def suggest_balance(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    if rnd.status != "LIVE":
        raise HTTPException(400, "Round must be LIVE")
    day = db.get(TournamentDay, rnd.tournament_day_id)
    if day.typ != "MTT":
        raise HTTPException(400, "Balance only applies to MTT rounds")

    counts = {}
    for tbl in rnd.game_tables:
        counts[tbl.id] = sum(1 for e in tbl.entries if e.status == "SEATED")

    result = find_mtt_balance_move(counts)
    if result is None:
        raise HTTPException(400, "Tables are already balanced")

    src_id, tgt_id = result
    src = db.get(GameTable, src_id)
    tgt = db.get(GameTable, tgt_id)
    return BalanceSuggestion(
        source_table_id=src_id,
        target_table_id=tgt_id,
        message=(
            f"Move next-BB player from Table {src.nummer} ({counts[src_id]} players) "
            f"to Table {tgt.nummer} ({counts[tgt_id]} players)"
        ),
    )


# ── Internal helpers ──────────────────────────────────────────────────────────

def _advance_status(round_id: int, expected: str, next_status: str, db) -> Round:
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    if rnd.status != expected:
        raise HTTPException(400, f"Round must be in {expected} status (currently {rnd.status})")
    rnd.status = next_status
    db.commit()
    db.refresh(rnd)
    return rnd


def _finish_sng(rnd: Round, db):
    for tbl in rnd.game_tables:
        real_entries = [e for e in tbl.entries if not e.ist_ghost and e.status in ("SEATED", "FINISHED")]
        seated = [e for e in real_entries if e.status == "SEATED"]
        if len(seated) > 1:
            raise HTTPException(400, f"Table {tbl.nummer} still has {len(seated)} active players – eliminate down to 1 winner first")
        if len(seated) == 1:
            seated[0].status = "FINISHED"
            seated[0].platzierung = 1

        n_real = tbl.n_real or len(real_entries)
        for e in real_entries:
            gp, b, total = calc_points(e.platzierung, n_real)
            e.grundpunkte = gp
            e.bonus = b
            e.gesamtpunkte = total


def _finish_mtt(rnd: Round, db):
    real_entries = [
        e for e in rnd.entries
        if not e.ist_ghost and e.status in ("SEATED", "FINISHED")
    ]
    seated = [e for e in real_entries if e.status == "SEATED"]
    if len(seated) > 1:
        raise HTTPException(400, f"MTT still has {len(seated)} active players – eliminate down to 1 winner first")
    if len(seated) == 1:
        seated[0].status = "FINISHED"
        seated[0].platzierung = 1

    n_real = len(real_entries)
    for e in real_entries:
        gp, b, total = calc_points(e.platzierung, n_real)
        e.grundpunkte = gp
        e.bonus = b
        e.gesamtpunkte = total


def _entry_out(e: Entry) -> EntryOut:
    return EntryOut(
        id=e.id,
        round_id=e.round_id,
        game_table_id=e.game_table_id,
        player_id=e.player_id,
        player_name=e.player.name if e.player else None,
        ist_ghost=e.ist_ghost,
        sitz_nummer=e.sitz_nummer,
        status=e.status,
        platzierung=e.platzierung,
        grundpunkte=e.grundpunkte,
        bonus=e.bonus,
        gesamtpunkte=e.gesamtpunkte,
    )


def _round_detail(rnd: Round, db) -> dict:
    tables = []
    for tbl in sorted(rnd.game_tables, key=lambda t: t.nummer):
        t_entries = sorted(tbl.entries, key=lambda e: e.sitz_nummer or 0)
        tables.append({
            "id": tbl.id,
            "nummer": tbl.nummer,
            "n_real": tbl.n_real,
            "entries": [_entry_out(e).model_dump() for e in t_entries],
        })
    unassigned = [e for e in rnd.entries if e.game_table_id is None]
    return {
        "id": rnd.id,
        "tournament_day_id": rnd.tournament_day_id,
        "nummer": rnd.nummer,
        "status": rnd.status,
        "tables": tables,
        "unassigned_entries": [_entry_out(e).model_dump() for e in unassigned],
    }
