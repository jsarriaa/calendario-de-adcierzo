"""Configuración leída de variables de entorno (ver .env.example)."""
import os
import secrets
from pathlib import Path

DATA_DIR = Path(os.environ.get("ADVIENTO_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "adviento.sqlite3"

# Código que hay que escribir para poder crear calendarios.
# Si está vacío, cualquiera que llegue a la web puede crear uno (no recomendado si está en internet).
INVITE_CODE = os.environ.get("ADVIENTO_INVITE_CODE", "").strip()

# Zona horaria por defecto para abrir las puertas a medianoche.
DEFAULT_TZ = os.environ.get("ADVIENTO_TZ", "Europe/Madrid")

# Dirección pública (p. ej. https://raspberrypi.tu-red.ts.net). Si está vacía se deduce de la petición.
PUBLIC_URL = os.environ.get("ADVIENTO_PUBLIC_URL", "").strip().rstrip("/")

MAX_UPLOAD_MB = int(os.environ.get("ADVIENTO_MAX_UPLOAD_MB", "40"))

# Pon true si se sirve por HTTPS (Tailscale Funnel / Cloudflare): las cookies se marcan como Secure.
SECURE_COOKIES = os.environ.get("ADVIENTO_SECURE_COOKIES", "false").lower() in ("1", "true", "yes")


def _load_secret() -> str:
    env = os.environ.get("ADVIENTO_SECRET_KEY")
    if env:
        return env
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    f = DATA_DIR / "secret.key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
        f.chmod(0o600)
    return f.read_text().strip()


SECRET_KEY = _load_secret()
