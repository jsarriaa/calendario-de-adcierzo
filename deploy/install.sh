#!/usr/bin/env bash
# Instala o actualiza el Calendario de Adcierzo en una Raspberry Pi (o cualquier Debian/Ubuntu con systemd).
# Uso:  curl -fsSL https://raw.githubusercontent.com/jsarriaa/calendario-de-adcierzo/main/deploy/install.sh | bash
# Se puede volver a ejecutar para actualizar: no toca tu .env ni tus datos.
set -euo pipefail

REPO="https://github.com/jsarriaa/calendario-de-adcierzo.git"
DIR="${ADVIENTO_DIR:-$HOME/adviento}"
PORT="${ADVIENTO_PORT:-8765}"
USER_NAME="$(id -un)"

say() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[aviso] %s\033[0m\n' "$*"; }

say "Sistema"
uname -a
. /etc/os-release 2>/dev/null && echo "$PRETTY_NAME"
python3 --version || { echo "Falta python3"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
  || { echo "Hace falta Python 3.10 o superior"; exit 1; }

say "Paquetes del sistema"
MISSING=()
for pkg in git python3-venv; do dpkg -s "$pkg" >/dev/null 2>&1 || MISSING+=("$pkg"); done
if ((${#MISSING[@]})); then
  echo "Instalando: ${MISSING[*]}"
  sudo apt-get update -qq && sudo apt-get install -y -qq "${MISSING[@]}"
else
  echo "git y python3-venv ya están"
fi

say "Código en $DIR"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" pull --ff-only
else
  git clone "$REPO" "$DIR"
fi
git -C "$DIR" log --oneline -1

say "Entorno de Python"
cd "$DIR"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -c "import fastapi, PIL; print('fastapi', fastapi.__version__, '| pillow', PIL.__version__)"

say "Configuración (.env)"
mkdir -p data
if [ ! -f .env ]; then
  CODE="cierzo-$(python3 -c 'import secrets;print(secrets.token_hex(3))')"
  cat > .env <<EOF
ADVIENTO_INVITE_CODE=$CODE
ADVIENTO_PUBLIC_URL=
ADVIENTO_SECURE_COOKIES=false
ADVIENTO_TZ=Europe/Madrid
ADVIENTO_MAX_UPLOAD_MB=40
EOF
  chmod 600 .env
  echo "Creado .env con código de invitación: $CODE"
else
  echo ".env ya existe, no lo toco"
fi
grep -E '^ADVIENTO_(INVITE_CODE|PUBLIC_URL|SECURE_COOKIES)=' .env | sed 's/^/  /'

say "Servicio systemd"
SERVICE=/etc/systemd/system/adviento.service
TMP=$(mktemp)
cat > "$TMP" <<EOF
[Unit]
Description=Calendario de Adcierzo
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$DIR
EnvironmentFile=$DIR/.env
ExecStart=$DIR/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port $PORT --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$DIR/data
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
sudo install -m 644 "$TMP" "$SERVICE"
rm -f "$TMP"
sudo systemctl daemon-reload
sudo systemctl enable adviento >/dev/null 2>&1
sudo systemctl restart adviento

say "Comprobación"
OK=0
for i in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/salud" >/dev/null 2>&1; then OK=1; break; fi
  sleep 1
done
if [ "$OK" = 1 ]; then
  echo "Funciona: $(curl -fsS http://127.0.0.1:$PORT/salud)"
  echo "Portada: HTTP $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PORT/)"
else
  warn "El servicio no responde. Últimos registros:"
  sudo journalctl -u adviento -n 40 --no-pager
  exit 1
fi

say "Tailscale"
if command -v tailscale >/dev/null 2>&1; then
  tailscale status --self 2>/dev/null | head -3 || true
  tailscale funnel status 2>/dev/null || true
else
  echo "Tailscale no está instalado (hace falta para publicarlo en internet; ver README)."
fi

say "Listo"
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo "Servicio activo en el puerto $PORT (solo accesible desde la propia Pi)."
echo "Para probar desde tu PC en la misma red:  ssh -L $PORT:127.0.0.1:$PORT $USER_NAME@${IP:-<ip-de-la-pi>}"
echo "y abre http://localhost:$PORT"
