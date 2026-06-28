from collections import defaultdict

from fastapi import APIRouter, HTTPException

from ..core.scoring import calc_k, season_score
from ..deps import AdminUser, CurrentUser, DB
from ..models import Entry, GameTable, Player, Round, Season, TournamentDay
from ..schemas import (
    PlayerRankingOut,
    SeasonCreate,
    SeasonOut,
    SeasonRankingOut,
    SeasonUpdate,
)

router = APIRouter(prefix="/api/seasons", tags=["seasons"])


@router.get("", response_model=list[SeasonOut])
def list_seasons(db: DB, _: CurrentUser):
    return db.query(Season).order_by(Season.start_datum.desc()).all()


@router.post("", response_model=SeasonOut, status_code=201)
def create_season(body: SeasonCreate, db: DB, _: AdminUser):
    if body.kategorie not in ("SNG", "MTT"):
        raise HTTPException(400, "kategorie must be 'SNG' or 'MTT'")
    s = Season(
        bezeichnung=body.bezeichnung,
        start_datum=body.start_datum,
        ende_datum=body.ende_datum,
        kategorie=body.kategorie,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("/{season_id}", response_model=SeasonOut)
def get_season(season_id: int, db: DB, _: CurrentUser):
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")
    return s


@router.put("/{season_id}", response_model=SeasonOut)
def update_season(season_id: int, body: SeasonUpdate, db: DB, _: AdminUser):
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")
    if s.status == "geschlossen":
        raise HTTPException(400, "Cannot edit a closed season")
    if body.bezeichnung is not None:
        s.bezeichnung = body.bezeichnung
    if body.start_datum is not None:
        s.start_datum = body.start_datum
    if body.ende_datum is not None:
        s.ende_datum = body.ende_datum
    db.commit()
    db.refresh(s)
    return s


@router.post("/{season_id}/close", response_model=SeasonOut)
def close_season(season_id: int, db: DB, _: AdminUser):
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")
    s.status = "geschlossen"
    db.commit()
    db.refresh(s)
    return s


@router.get("/{season_id}/ranking", response_model=SeasonRankingOut)
def season_ranking(season_id: int, db: DB, _: CurrentUser):
    return _build_ranking(season_id, db)


# ── helpers ───────────────────────────────────────────────────────────────────

def _build_ranking(season_id: int, db) -> SeasonRankingOut:
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")

    # Collect all scored entries for this season
    entries = (
        db.query(Entry)
        .join(Round, Entry.round_id == Round.id)
        .join(TournamentDay, Round.tournament_day_id == TournamentDay.id)
        .filter(
            TournamentDay.season_id == season_id,
            Entry.gesamtpunkte.is_not(None),
            Entry.ist_ghost == False,
        )
        .all()
    )

    # Group by player
    by_player: dict[int, list[Entry]] = defaultdict(list)
    for e in entries:
        if e.player_id is not None:
            by_player[e.player_id].append(e)

    rows: list[PlayerRankingOut] = []
    for player_id, player_entries in by_player.items():
        player = db.get(Player, player_id)
        if not player:
            continue
        results = [e.gesamtpunkte for e in player_entries]
        wins = sum(1 for e in player_entries if e.platzierung == 1)
        seconds = sum(1 for e in player_entries if e.platzierung == 2)
        thirds = sum(1 for e in player_entries if e.platzierung == 3)
        k = calc_k(len(results))
        rows.append(
            PlayerRankingOut(
                rank=0,
                player_id=player_id,
                player_name=player.name,
                saisonpunkte=season_score(results),
                n_results=len(results),
                k_results=k,
                wins=wins,
                seconds=seconds,
                thirds=thirds,
                results=sorted(results, reverse=True),
            )
        )

    # Sort: (a) saisonpunkte desc, (b) wins desc, (c) seconds desc, (d) thirds desc
    rows.sort(key=lambda r: (-r.saisonpunkte, -r.wins, -r.seconds, -r.thirds))

    # Assign ranks (shared rank on full tie)
    rank = 0
    for i, row in enumerate(rows):
        if i == 0 or (
            row.saisonpunkte != rows[i - 1].saisonpunkte
            or row.wins != rows[i - 1].wins
            or row.seconds != rows[i - 1].seconds
            or row.thirds != rows[i - 1].thirds
        ):
            rank = i + 1
        row.rank = rank

    from ..schemas import SeasonOut
    return SeasonRankingOut(season=SeasonOut.model_validate(s), rankings=rows)
