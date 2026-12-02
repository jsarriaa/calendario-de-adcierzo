"""Contraseñas, tokens, cookies firmadas y un limitador de intentos sencillo."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from . import config


def new_id(n: int = 8) -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


def new_token() -> str:
    return secrets.token_urlsafe(24)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, salt_hex, h_hex = stored.split("$")
        h = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
        return hmac.compare_digest(h.hex(), h_hex)
    except Exception:
        return False


def normalize(text: str) -> str:
    """Para comparar respuestas de acertijos y contraseñas sin líos de mayúsculas, tildes ni espacios."""
    import unicodedata

    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.lower().split())


def access_cookie_value(cal_id: str, password_hash: str) -> str:
    msg = f"{cal_id}:{password_hash}".encode()
    return hmac.new(config.SECRET_KEY.encode(), msg, hashlib.sha256).hexdigest()


def access_cookie_ok(cal, cookie: str | None) -> bool:
    if not cal["password_hash"]:
        return True
    if not cookie:
        return False
    return hmac.compare_digest(cookie, access_cookie_value(cal["id"], cal["password_hash"]))


class RateLimiter:
    """Máximo `limit` intentos por clave en `window` segundos (en memoria)."""

    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


password_limiter = RateLimiter(limit=10, window=300)
riddle_limiter = RateLimiter(limit=30, window=300)
create_limiter = RateLimiter(limit=10, window=3600)
