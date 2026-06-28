# APC Turnierverwaltung – Betriebs-Runbook

## Erstkonfiguration (einmalig)

```bash
# 1. Repository klonen und ins Verzeichnis wechseln
git clone <repo-url> /opt/poker && cd /opt/poker

# 2. Umgebungsvariablen setzen
cp .env.example .env
nano .env           # JWT_SECRET, ADMIN_NAME, ADMIN_PASSWORD ausfüllen

# 3. Stack starten (erster Start legt DB + Admin-User an)
docker compose up -d

# 4. Prüfen ob alles läuft
docker compose ps
docker compose logs app --tail 50
```

Das Webinterface ist danach unter `https://turnier.allgaeuer-pokerclub.de` erreichbar.

---

## Tägliche Backups einrichten

```bash
# Backup-Verzeichnis anlegen
mkdir -p /backups/poker
chmod 700 /backups/poker

# Cron eintragen (täglich 03:00 Uhr)
(crontab -l 2>/dev/null; echo "0 3 * * * /opt/poker/scripts/backup.sh >> /var/log/poker-backup.log 2>&1") | crontab -
```

Backups liegen in `/backups/poker/poker-YYYYMMDD-HHMMSS.db`.

---

## Neustart / Update

```bash
cd /opt/poker

# Nur Neustarten (z.B. nach Absturz)
docker compose restart

# Update aus Git + Rebuild
git pull
docker compose build app
docker compose up -d
```

---

## Neuen Operator-Login anlegen

```bash
cd /opt/poker

# Temporäres Skript ausführen
docker exec -it poker-app-1 python - <<'EOF'
import sys; sys.path.insert(0, '/app')
from app.database import SessionLocal
from app.models import User
from app.routers.auth import hash_password

db = SessionLocal()
name = "neuer-operator"     # anpassen
pw   = "sicheres-passwort"  # anpassen
u = User(name=name, rolle="operator", pw_hash=hash_password(pw))
db.add(u); db.commit()
print(f"User '{name}' (operator) angelegt.")
db.close()
EOF
```

---

## Restore aus Backup

```bash
# Stack stoppen
docker compose stop app

# Backup-Datei ins Docker-Volume kopieren
docker run --rm \
  -v poker_poker_data:/data \
  -v /backups/poker:/backup:ro \
  alpine cp /backup/poker-20250101-030000.db /data/poker.db

# Stack wieder starten
docker compose start app
```

---

## Rangliste in WordPress einbinden

**Option A – iframe:**
```html
<iframe src="https://turnier.allgaeuer-pokerclub.de/api/public/seasons/1/ranking.html"
        width="100%" height="600" frameborder="0"></iframe>
```

**Option B – REST-JSON:**
```
GET https://turnier.allgaeuer-pokerclub.de/api/public/seasons/1/ranking
```

Die Saison-ID ist die numerische ID aus der App (sichtbar in der URL beim Öffnen einer Saison).

---

## Logs einsehen

```bash
docker compose logs app   --tail 100 -f
docker compose logs caddy --tail 100 -f
```

---

## Häufige Probleme

| Symptom | Lösung |
|---|---|
| Login schlägt fehl | `.env`-Datei prüfen; `JWT_SECRET` gesetzt? |
| App startet nicht | `docker compose logs app` lesen; DB-Pfad `/data/` beschreibbar? |
| Caddy bekommt kein Zertifikat | DNS-Eintrag auf VPS-IP prüfen; Port 80/443 offen? |
| Falsches Ergebnis nachträglich korrigieren | Admin-Login → Ergebnis-Detail → Korrektur (PATCH /api/entries/{id}) |
