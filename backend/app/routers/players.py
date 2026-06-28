from fastapi import APIRouter, HTTPException

from ..deps import AdminUser, CurrentUser, DB
from ..models import Player
from ..schemas import PlayerCreate, PlayerOut, PlayerUpdate

router = APIRouter(prefix="/api/players", tags=["players"])


@router.get("", response_model=list[PlayerOut])
def list_players(db: DB, _: CurrentUser):
    return db.query(Player).order_by(Player.name).all()


@router.post("", response_model=PlayerOut, status_code=201)
def create_player(body: PlayerCreate, db: DB, _: AdminUser):
    if body.typ not in ("mitglied", "gast"):
        raise HTTPException(400, "typ must be 'mitglied' or 'gast'")
    player = Player(name=body.name.strip(), typ=body.typ)
    db.add(player)
    db.commit()
    db.refresh(player)
    return player


@router.put("/{player_id}", response_model=PlayerOut)
def update_player(player_id: int, body: PlayerUpdate, db: DB, _: AdminUser):
    player = db.get(Player, player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    if body.name is not None:
        player.name = body.name.strip()
    if body.typ is not None:
        if body.typ not in ("mitglied", "gast"):
            raise HTTPException(400, "typ must be 'mitglied' or 'gast'")
        player.typ = body.typ
    db.commit()
    db.refresh(player)
    return player


@router.delete("/{player_id}", status_code=204)
def delete_player(player_id: int, db: DB, _: AdminUser):
    player = db.get(Player, player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    db.delete(player)
    db.commit()
