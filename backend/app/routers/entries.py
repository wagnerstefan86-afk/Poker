from fastapi import APIRouter, HTTPException

from ..core.scoring import calc_points
from ..deps import AdminUser, CurrentUser, DB
from ..models import Entry, GameTable, Player, Round, TournamentDay
from ..schemas import (
    CheckinRequest,
    ClaimGhostRequest,
    EntryCorrection,
    EntryOut,
    GhostRequest,
    MoveTableRequest,
    WalkInRequest,
)

router = APIRouter(prefix="/api", tags=["entries"])


# ── List entries for a round ──────────────────────────────────────────────────

@router.get("/rounds/{round_id}/entries", response_model=list[EntryOut])
def list_entries(round_id: int, db: DB, _: CurrentUser):
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    return [_eout(e) for e in rnd.entries]


# ── Check-in (real player already in the DB) ──────────────────────────────────

@router.post("/rounds/{round_id}/checkin", response_model=EntryOut, status_code=201)
def checkin(round_id: int, body: CheckinRequest, db: DB, _: CurrentUser):
    rnd = _require_round(round_id, db)
    _require_checkin_open(rnd)
    player = db.get(Player, body.player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    _assert_no_duplicate(rnd, body.player_id, db)
    entry = Entry(round_id=round_id, player_id=body.player_id, ist_ghost=False, status="REGISTERED")
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Walk-in (new or anonymous player) ────────────────────────────────────────

@router.post("/rounds/{round_id}/walkin", response_model=EntryOut, status_code=201)
def walkin(round_id: int, body: WalkInRequest, db: DB, _: CurrentUser):
    rnd = _require_round(round_id, db)
    _require_checkin_open(rnd)
    if body.typ not in ("mitglied", "gast"):
        raise HTTPException(400, "typ must be 'mitglied' or 'gast'")
    player = Player(name=body.name.strip(), typ=body.typ)
    db.add(player)
    db.flush()
    _assert_no_duplicate(rnd, player.id, db)
    entry = Entry(round_id=round_id, player_id=player.id, ist_ghost=False, status="REGISTERED")
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Ghost (SNG only) ──────────────────────────────────────────────────────────

@router.post("/rounds/{round_id}/ghost", response_model=EntryOut, status_code=201)
def add_ghost(round_id: int, body: GhostRequest, db: DB, _: CurrentUser):
    rnd = _require_round(round_id, db)
    _require_checkin_open(rnd)
    day = db.get(TournamentDay, rnd.tournament_day_id)
    if day.typ != "SNG":
        raise HTTPException(400, "Ghosts are only allowed in SNG rounds")
    if body.player_id is not None:
        _assert_no_duplicate(rnd, body.player_id, db)
    entry = Entry(
        round_id=round_id,
        player_id=body.player_id,
        ist_ghost=True,
        status="GHOST_ACTIVE",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Claim ghost ───────────────────────────────────────────────────────────────

@router.post("/entries/{entry_id}/claim", response_model=EntryOut)
def claim_ghost(entry_id: int, body: ClaimGhostRequest, db: DB, _: CurrentUser):
    entry = db.get(Entry, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    if entry.status != "GHOST_ACTIVE":
        raise HTTPException(400, "Entry is not an active ghost")
    rnd = db.get(Round, entry.round_id)
    _assert_no_duplicate(rnd, body.player_id, db, exclude_entry_id=entry_id)
    player = db.get(Player, body.player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    entry.player_id = body.player_id
    entry.ist_ghost = False
    entry.status = "SEATED"
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Remove un-seated entry ────────────────────────────────────────────────────

@router.delete("/entries/{entry_id}", status_code=204)
def remove_entry(entry_id: int, db: DB, _: CurrentUser):
    entry = db.get(Entry, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    rnd = db.get(Round, entry.round_id)
    if rnd.status not in ("ANGELEGT", "ANMELDUNG_OFFEN", "CHECK_IN"):
        raise HTTPException(400, "Cannot remove entries once seating/live has started")
    db.delete(entry)
    db.commit()


# ── Eliminate (LIVE) ──────────────────────────────────────────────────────────

@router.post("/entries/{entry_id}/eliminate", response_model=EntryOut)
def eliminate(entry_id: int, db: DB, _: CurrentUser):
    entry = db.get(Entry, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    if entry.ist_ghost or entry.status not in ("SEATED",):
        raise HTTPException(400, "Only active (SEATED) real players can be eliminated")
    rnd = db.get(Round, entry.round_id)
    if rnd.status != "LIVE":
        raise HTTPException(400, "Round is not LIVE")

    day = db.get(TournamentDay, rnd.tournament_day_id)
    placement = _next_placement(entry, rnd, day.typ, db)

    entry.status = "FINISHED"
    entry.platzierung = placement
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Move entry to another table (MTT balance) ─────────────────────────────────

@router.post("/entries/{entry_id}/move-table", response_model=EntryOut)
def move_table(entry_id: int, body: MoveTableRequest, db: DB, _: CurrentUser):
    entry = db.get(Entry, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    rnd = db.get(Round, entry.round_id)
    if rnd.status != "LIVE":
        raise HTTPException(400, "Round must be LIVE")
    day = db.get(TournamentDay, rnd.tournament_day_id)
    if day.typ != "MTT":
        raise HTTPException(400, "Table moves only in MTT rounds")
    target = db.get(GameTable, body.target_table_id)
    if not target or target.round_id != entry.round_id:
        raise HTTPException(404, "Target table not found in this round")
    if entry.status != "SEATED":
        raise HTTPException(400, "Only SEATED players can be moved")

    # Assign next available seat at target table
    used_seats = {e.sitz_nummer for e in target.entries if e.sitz_nummer is not None}
    seat = 1
    while seat in used_seats:
        seat += 1

    entry.game_table_id = body.target_table_id
    entry.sitz_nummer = seat
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Admin correction ──────────────────────────────────────────────────────────

@router.patch("/entries/{entry_id}", response_model=EntryOut)
def correct_entry(entry_id: int, body: EntryCorrection, db: DB, _: AdminUser):
    entry = db.get(Entry, entry_id)
    if not entry:
        raise HTTPException(404, "Entry not found")
    if body.platzierung is not None:
        entry.platzierung = body.platzierung
    if body.gesamtpunkte is not None:
        entry.gesamtpunkte = body.gesamtpunkte
    db.commit()
    db.refresh(entry)
    return _eout(entry)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _require_round(round_id: int, db) -> Round:
    rnd = db.get(Round, round_id)
    if not rnd:
        raise HTTPException(404, "Round not found")
    return rnd


def _require_checkin_open(rnd: Round):
    if rnd.status not in ("ANGELEGT", "ANMELDUNG_OFFEN", "CHECK_IN"):
        raise HTTPException(400, f"Check-in not open (round status: {rnd.status})")


def _assert_no_duplicate(rnd: Round, player_id: int, db, exclude_entry_id: int | None = None):
    existing = db.query(Entry).filter(
        Entry.round_id == rnd.id,
        Entry.player_id == player_id,
        Entry.status != "GHOST_REMOVED",
    )
    if exclude_entry_id is not None:
        existing = existing.filter(Entry.id != exclude_entry_id)
    if existing.first():
        raise HTTPException(409, "Player already registered in this round")


def _next_placement(entry: Entry, rnd: Round, typ: str, db) -> int:
    """Compute the placement for a newly eliminated player."""
    if typ == "SNG":
        tbl = db.get(GameTable, entry.game_table_id)
        n_real = tbl.n_real
        if n_real is None:
            # Ghost cutoff not yet done – count current real entries
            n_real = sum(
                1 for e in tbl.entries
                if not e.ist_ghost and e.status in ("SEATED", "FINISHED")
            )
        already_out = sum(1 for e in tbl.entries if not e.ist_ghost and e.status == "FINISHED")
    else:
        # MTT: whole round
        n_real = sum(
            1 for e in rnd.entries
            if not e.ist_ghost and e.status in ("SEATED", "FINISHED")
        )
        already_out = sum(1 for e in rnd.entries if not e.ist_ghost and e.status == "FINISHED")
    return n_real - already_out


def _eout(e: Entry) -> EntryOut:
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
