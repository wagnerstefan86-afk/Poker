from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict


# ── Auth ──────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    name: str
    rolle: str
    model_config = ConfigDict(from_attributes=True)


# ── Players ───────────────────────────────────────────────────────────────────

class PlayerCreate(BaseModel):
    name: str
    typ: str = "mitglied"


class PlayerUpdate(BaseModel):
    name: Optional[str] = None
    typ: Optional[str] = None


class PlayerOut(BaseModel):
    id: int
    name: str
    typ: str
    model_config = ConfigDict(from_attributes=True)


# ── Seasons ───────────────────────────────────────────────────────────────────

class SeasonCreate(BaseModel):
    bezeichnung: str
    start_datum: date
    ende_datum: Optional[date] = None
    kategorie: str  # SNG | MTT


class SeasonUpdate(BaseModel):
    bezeichnung: Optional[str] = None
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None


class SeasonOut(BaseModel):
    id: int
    bezeichnung: str
    start_datum: Optional[date]
    ende_datum: Optional[date]
    status: str
    kategorie: str
    model_config = ConfigDict(from_attributes=True)


# ── Tournament Days ───────────────────────────────────────────────────────────

class DayCreate(BaseModel):
    datum: date
    typ: str  # SNG | MTT


class DayOut(BaseModel):
    id: int
    season_id: int
    datum: date
    typ: str
    model_config = ConfigDict(from_attributes=True)


# ── Rounds ────────────────────────────────────────────────────────────────────

class RoundCreate(BaseModel):
    nummer: int


class RoundOut(BaseModel):
    id: int
    tournament_day_id: int
    nummer: int
    status: str
    model_config = ConfigDict(from_attributes=True)


# ── Tables ────────────────────────────────────────────────────────────────────

class TableOut(BaseModel):
    id: int
    nummer: int
    n_real: Optional[int]
    model_config = ConfigDict(from_attributes=True)


# ── Entries ───────────────────────────────────────────────────────────────────

class EntryOut(BaseModel):
    id: int
    round_id: int
    game_table_id: Optional[int]
    player_id: Optional[int]
    player_name: Optional[str] = None
    ist_ghost: bool
    sitz_nummer: Optional[int]
    status: str
    platzierung: Optional[int]
    grundpunkte: Optional[int]
    bonus: Optional[int]
    gesamtpunkte: Optional[int]
    model_config = ConfigDict(from_attributes=True)


class CheckinRequest(BaseModel):
    player_id: int


class WalkInRequest(BaseModel):
    name: str
    typ: str = "gast"


class GhostRequest(BaseModel):
    player_id: Optional[int] = None  # None = anonymous ghost (seat filler)


class ClaimGhostRequest(BaseModel):
    player_id: int


class MoveTableRequest(BaseModel):
    target_table_id: int


class EntryCorrection(BaseModel):
    platzierung: Optional[int] = None
    gesamtpunkte: Optional[int] = None


# ── Seating ───────────────────────────────────────────────────────────────────

class SeatingOut(BaseModel):
    tables: list[TableOut]
    entries: list[EntryOut]


class BalanceSuggestion(BaseModel):
    source_table_id: int
    target_table_id: int
    message: str


# ── Ranking ───────────────────────────────────────────────────────────────────

class PlayerRankingOut(BaseModel):
    rank: int
    player_id: int
    player_name: str
    saisonpunkte: int
    n_results: int
    k_results: int
    wins: int
    seconds: int
    thirds: int
    results: list[int]


class SeasonRankingOut(BaseModel):
    season: SeasonOut
    rankings: list[PlayerRankingOut]
