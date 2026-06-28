from fastapi import APIRouter, HTTPException

from ..deps import CurrentUser, DB
from ..models import Round, Season, TournamentDay
from ..schemas import DayCreate, DayOut, RoundOut

router = APIRouter(prefix="/api", tags=["days"])


@router.get("/seasons/{season_id}/days", response_model=list[DayOut])
def list_days(season_id: int, db: DB, _: CurrentUser):
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")
    return db.query(TournamentDay).filter(TournamentDay.season_id == season_id).order_by(TournamentDay.datum).all()


@router.post("/seasons/{season_id}/days", response_model=DayOut, status_code=201)
def create_day(season_id: int, body: DayCreate, db: DB, _: CurrentUser):
    s = db.get(Season, season_id)
    if not s:
        raise HTTPException(404, "Season not found")
    if s.status == "geschlossen":
        raise HTTPException(400, "Season is closed")
    if body.typ not in ("SNG", "MTT"):
        raise HTTPException(400, "typ must be 'SNG' or 'MTT'")
    day = TournamentDay(season_id=season_id, datum=body.datum, typ=body.typ)
    db.add(day)
    db.commit()
    db.refresh(day)
    return day


@router.get("/days/{day_id}", response_model=DayOut)
def get_day(day_id: int, db: DB, _: CurrentUser):
    day = db.get(TournamentDay, day_id)
    if not day:
        raise HTTPException(404, "Day not found")
    return day


@router.get("/days/{day_id}/rounds", response_model=list[RoundOut])
def list_rounds(day_id: int, db: DB, _: CurrentUser):
    day = db.get(TournamentDay, day_id)
    if not day:
        raise HTTPException(404, "Day not found")
    return db.query(Round).filter(Round.tournament_day_id == day_id).order_by(Round.nummer).all()


@router.post("/days/{day_id}/rounds", response_model=RoundOut, status_code=201)
def create_round(day_id: int, db: DB, _: CurrentUser):
    day = db.get(TournamentDay, day_id)
    if not day:
        raise HTTPException(404, "Day not found")
    # SNG: max 3 rounds, MTT: max 1
    existing = db.query(Round).filter(Round.tournament_day_id == day_id).count()
    if day.typ == "MTT" and existing >= 1:
        raise HTTPException(400, "MTT days have exactly one round")
    if day.typ == "SNG" and existing >= 3:
        raise HTTPException(400, "SNG days have at most 3 rounds")
    nummer = existing + 1
    rnd = Round(tournament_day_id=day_id, nummer=nummer)
    db.add(rnd)
    db.commit()
    db.refresh(rnd)
    return rnd
