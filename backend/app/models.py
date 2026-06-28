from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .database import Base


class Player(Base):
    __tablename__ = "players"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    typ = Column(String, nullable=False, default="mitglied")  # mitglied | gast


class Season(Base):
    __tablename__ = "seasons"
    id = Column(Integer, primary_key=True)
    bezeichnung = Column(String, nullable=False)
    start_datum = Column(Date)
    ende_datum = Column(Date, nullable=True)
    status = Column(String, nullable=False, default="offen")  # offen | geschlossen
    kategorie = Column(String, nullable=False)  # SNG | MTT
    tournament_days = relationship("TournamentDay", back_populates="season", cascade="all, delete-orphan")


class TournamentDay(Base):
    __tablename__ = "tournament_days"
    id = Column(Integer, primary_key=True)
    season_id = Column(Integer, ForeignKey("seasons.id"), nullable=False)
    datum = Column(Date, nullable=False)
    typ = Column(String, nullable=False)  # SNG | MTT
    season = relationship("Season", back_populates="tournament_days")
    rounds = relationship("Round", back_populates="tournament_day", cascade="all, delete-orphan")


class Round(Base):
    __tablename__ = "rounds"
    id = Column(Integer, primary_key=True)
    tournament_day_id = Column(Integer, ForeignKey("tournament_days.id"), nullable=False)
    nummer = Column(Integer, nullable=False)  # 1..3 for SNG, 1 for MTT
    status = Column(String, nullable=False, default="ANGELEGT")
    # ANGELEGT | ANMELDUNG_OFFEN | CHECK_IN | SEATING | LIVE | ABGESCHLOSSEN
    tournament_day = relationship("TournamentDay", back_populates="rounds")
    game_tables = relationship("GameTable", back_populates="round", cascade="all, delete-orphan")
    entries = relationship("Entry", back_populates="round", cascade="all, delete-orphan")


class GameTable(Base):
    __tablename__ = "game_tables"
    id = Column(Integer, primary_key=True)
    round_id = Column(Integer, ForeignKey("rounds.id"), nullable=False)
    nummer = Column(Integer, nullable=False)
    n_real = Column(Integer, nullable=True)  # frozen at ghost cutoff (SNG) or finish (MTT)
    round = relationship("Round", back_populates="game_tables")
    entries = relationship("Entry", back_populates="game_table")


class Entry(Base):
    __tablename__ = "entries"
    id = Column(Integer, primary_key=True)
    round_id = Column(Integer, ForeignKey("rounds.id"), nullable=False)
    game_table_id = Column(Integer, ForeignKey("game_tables.id"), nullable=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=True)  # null = unregistered ghost
    ist_ghost = Column(Boolean, nullable=False, default=False)
    sitz_nummer = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="REGISTERED")
    # REGISTERED | SEATED | FINISHED | GHOST_ACTIVE | GHOST_CLAIMED | GHOST_REMOVED
    platzierung = Column(Integer, nullable=True)
    grundpunkte = Column(Integer, nullable=True)
    bonus = Column(Integer, nullable=True)
    gesamtpunkte = Column(Integer, nullable=True)
    round = relationship("Round", back_populates="entries")
    game_table = relationship("GameTable", back_populates="entries")
    player = relationship("Player")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    rolle = Column(String, nullable=False)  # admin | operator
    pw_hash = Column(String, nullable=False)
