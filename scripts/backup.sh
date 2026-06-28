#!/usr/bin/env bash
# Daily SQLite backup – add to cron: 0 3 * * * /opt/poker/scripts/backup.sh
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/backups/poker}"
CONTAINER="${CONTAINER:-poker-app-1}"   # adjust to actual container name
KEEP_DAYS="${KEEP_DAYS:-30}"

mkdir -p "$BACKUP_DIR"

STAMP=$(date +%Y%m%d-%H%M%S)
DEST="$BACKUP_DIR/poker-$STAMP.db"

# SQLite online backup via sqlite3 inside the container
docker exec "$CONTAINER" sqlite3 /data/poker.db ".backup /tmp/poker-backup.db"
docker cp "$CONTAINER":/tmp/poker-backup.db "$DEST"
docker exec "$CONTAINER" rm -f /tmp/poker-backup.db

echo "Backup written to $DEST ($(du -sh "$DEST" | cut -f1))"

# Prune old backups
find "$BACKUP_DIR" -name "poker-*.db" -mtime +"$KEEP_DAYS" -delete
echo "Pruned backups older than $KEEP_DAYS days."
