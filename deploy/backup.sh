#!/usr/bin/env bash
# Copia de seguridad de la base de datos y las fotos. Uso: deploy/backup.sh [carpeta_destino]
set -euo pipefail
cd "$(dirname "$0")/.."
DEST="${1:-$HOME/adviento-backups}"
mkdir -p "$DEST"
STAMP=$(date +%Y%m%d-%H%M)
sqlite3 data/adviento.sqlite3 ".backup '$DEST/adviento-$STAMP.sqlite3'" 2>/dev/null \
  || python3 -c "import sqlite3,sys;s=sqlite3.connect('data/adviento.sqlite3');d=sqlite3.connect(sys.argv[1]);s.backup(d)" "$DEST/adviento-$STAMP.sqlite3"
tar czf "$DEST/uploads-$STAMP.tar.gz" -C data uploads 2>/dev/null || true
echo "Copia guardada en $DEST"
