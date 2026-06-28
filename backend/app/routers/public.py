"""Public endpoints – no authentication required (for WordPress integration)."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import DB
from ..routers.seasons import _build_ranking
from ..schemas import SeasonRankingOut

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/seasons/{season_id}/ranking", response_model=SeasonRankingOut)
def public_ranking_json(season_id: int, db: DB):
    """JSON ranking for WP REST integration. No auth required."""
    return _build_ranking(season_id, db)


@router.get("/seasons/{season_id}/ranking.html", response_class=HTMLResponse)
def public_ranking_html(season_id: int, db: DB):
    """Embeddable HTML ranking table (iframe-friendly)."""
    ranking = _build_ranking(season_id, db)
    s = ranking.season
    rows_html = ""
    for r in ranking.rankings:
        top5_class = ' class="top5"' if r.rank <= 5 else ""
        rows_html += (
            f'<tr{top5_class}>'
            f"<td>{r.rank}</td>"
            f"<td>{_esc(r.player_name)}</td>"
            f"<td>{r.saisonpunkte}</td>"
            f"<td>{r.n_results} ({r.k_results} gew.)</td>"
            f"<td>{r.wins}</td>"
            f"</tr>"
        )
    return HTMLResponse(f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rangliste {_esc(s.bezeichnung)}</title>
<style>
  body{{font-family:sans-serif;margin:0;padding:1rem;}}
  h2{{margin:0 0 .75rem;}}
  table{{border-collapse:collapse;width:100%;}}
  th,td{{border:1px solid #ddd;padding:.45rem .7rem;text-align:left;}}
  th{{background:#1a237e;color:#fff;}}
  tr.top5 td{{background:#fff9c4;font-weight:600;}}
  tr:nth-child(even){{background:#f5f5f5;}}
  tr.top5:nth-child(even){{background:#fff176;}}
</style>
</head>
<body>
<h2>Rangliste – {_esc(s.bezeichnung)}</h2>
<p>{s.kategorie} &bull; Status: {s.status}</p>
<table>
<thead><tr><th>#</th><th>Spieler</th><th>Punkte</th><th>Ergebnisse</th><th>Siege</th></tr></thead>
<tbody>{rows_html}</tbody>
</table>
</body>
</html>""")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
