"""Reglas del calendario: cuándo se abre cada puerta, cómo se genera desde el cuestionario
y qué se le envía a quien lo abre."""
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DOOR_TYPES = {
    "carta": "Carta / mensaje",
    "foto": "Foto",
    "fotos": "Varias fotos (como stories)",
    "puzzle": "Puzzle con una foto",
    "audio": "Nota de voz",
    "video": "Vídeo",
    "cancion": "Canción (enlace)",
    "vale": "Vale canjeable",
    "rasca": "Rasca triple (premio seguro)",
    "acertijo": "Acertijo",
    "numero": "Número secreto",
    "test": "Test (tipo Kahoot)",
    "mision": "Misión (te responde)",
    "final": "Gran final",
}

# Cómo se abre la puerta antes de ver lo que hay dentro
GESTURES = {
    "auto": "Automático (cada día uno distinto)",
    "lazo": "Tirar del lazo",
    "deslizar": "Deslizar",
    "mantener": "Mantener pulsado",
    "toques": "Tocar 5 veces",
    "ninguno": "Ninguno, se abre directamente",
}
_GESTURE_CYCLE = ["lazo", "deslizar", "mantener", "toques"]

# Cómo aparece una foto
REVEALS = {"normal": "Se ve directamente", "rascar": "Hay que rascarla", "polaroid": "Polaroid que se revela al frotar"}

THEMES = {
    "navidad": "Navidad clásica",
    "nieve": "Nieve (minimalista)",
    "romantico": "Romántico",
    "noche": "Noche estrellada",
}

RELATIONS = {"pareja": "Mi pareja", "amistad": "Un amigo o amiga", "familia": "Alguien de mi familia"}

# Una pegatina por día para el álbum
STICKERS = ["🎄", "⛄", "🎁", "🦌", "⭐", "🔔", "🧦", "🍪", "☕", "🕯️", "❄️", "🎅", "🧣", "🍫", "🎶", "💌",
            "🌟", "🎀", "🧤", "🏔️", "🍊", "🌰", "🦔", "🎆", "🍷", "🛷", "🪵", "🫖", "🐧", "🌙", "💫"]

MAX_PHOTOS = 10
MAX_RESPONSES = 6


def sticker(day: int) -> str:
    return STICKERS[(day - 1) % len(STICKERS)]


def gesture(door: dict) -> str:
    g = door["data"].get("gesture") or "auto"
    if g != "auto":
        return g if g in GESTURES else "lazo"
    if door["type"] == "final":
        return "lazo"
    return _GESTURE_CYCLE[(door["day"] - 1) % len(_GESTURE_CYCLE)]


def reveal(door: dict) -> str:
    d = door["data"]
    r = d.get("reveal") or ("rascar" if d.get("scratch") else "normal")
    return r if r in REVEALS else "normal"


# ---------------------------------------------------------------- fechas

def unlock_at(cal, day: int) -> datetime:
    start = date.fromisoformat(cal["start_date"])
    return datetime.combine(start + timedelta(days=day - 1), time(0, 0), ZoneInfo(cal["tz"]))


def now_in(cal) -> datetime:
    return datetime.now(ZoneInfo(cal["tz"]))


def is_unlocked(cal, day: int, now: datetime | None = None) -> bool:
    now = now or now_in(cal)
    return now >= unlock_at(cal, day)


def next_unlock(cal, now: datetime | None = None):
    """(día, fecha) de la próxima puerta por abrir, o None si ya están todas."""
    now = now or now_in(cal)
    for day in range(1, cal["num_days"] + 1):
        t = unlock_at(cal, day)
        if t > now:
            return day, t
    return None


# ---------------------------------------------------------------- canciones

_YT = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})")
_SP = re.compile(r"open\.spotify\.com/(?:intl-[a-z]+/)?(track|album|playlist|episode)/([A-Za-z0-9]+)")


def song_embed(url: str) -> str | None:
    if not url:
        return None
    if m := _YT.search(url):
        return f"https://www.youtube-nocookie.com/embed/{m.group(1)}"
    if m := _SP.search(url):
        return f"https://open.spotify.com/embed/{m.group(1)}/{m.group(2)}"
    return None


# ---------------------------------------------------------------- generador

def vale_title(text: str) -> str:
    t = text.strip().rstrip(".")
    if t.lower().startswith("vale"):
        return t[0].upper() + t[1:]
    return f"Vale por {t[0].lower() + t[1:]}" if t else "Vale"


def generate_doors(answers: dict, num_days: int, relation: str = "pareja", file_keys: set | None = None) -> list[dict]:
    """Convierte el cuestionario en las puertas: un bloque de campos por día (d<N>_tipo, d<N>_title…).

    Lo que no se ha rellenado no se completa con nada genérico: queda como puerta pendiente,
    con la idea guardada para que el editor la muestre.
    Cada puerta puede llevar «_file»/«_imgurl» (foto o vídeo principal) y, en los test,
    «_file»/«_imgurl» dentro de cada opción: main.py los guarda después de insertar.
    """
    from . import prompts

    file_keys = file_keys or set()
    a = {k: (v or "").strip() if isinstance(v, str) else v for k, v in answers.items()}
    name = a.get("recipient_name") or "esa persona"
    plan = dict(prompts.pick(relation, num_days))
    doors = []
    for day in range(1, num_days + 1):
        k = f"d{day}_"
        g = lambda f, default="": a.get(k + f) or default  # noqa: E731
        final = day == num_days
        default = None if final else plan[day]
        t = "final" if final else (g("type") if g("type") in prompts.QUIZ_TYPES else default["type"])
        if default and default["extra"] and not g("type"):
            t = default["type"]
        title = g("title") or ("El gran final" if final else default["title"])
        prompt = (g("q") or (f"Tu carta final para {name}" if final else default["q"])).replace("{name}", name)
        body = g("body")
        has_media = (k + "file") in file_keys or bool(g("imgurl"))
        door = {"day": day, "type": t, "title": title, "body": body, "auto": 0, "data": {"prompt": prompt},
                "_file": k + "file", "_imgurl": g("imgurl")}
        d = door["data"]
        if t in ("carta", "final"):
            done = bool(body or has_media)
        elif t in ("foto", "puzzle"):
            done = has_media
        elif t == "video":
            d["url"] = g("url")
            done = bool(d["url"] or has_media)
        elif t == "cancion":
            d["url"] = g("url")
            done = bool(d["url"])
        elif t in ("vale", "rasca"):
            done = bool(body)
            if done:
                door["title"], door["body"] = vale_title(body), g("note")
        elif t == "mision":
            done = bool(body)
        elif t == "numero":
            d["number"] = parse_number(g("number"))
            d["reward"] = g("reward")
            done = bool(body and d["number"])
        elif t == "acertijo":
            d["answers"] = [x.strip() for x in g("answers").split("|") if x.strip()]
            d["hint"], d["reward"] = g("hint"), g("reward") or "¡Correcto! Sabía que lo adivinarías."
            done = bool(body and d["answers"])
        elif t == "test":
            opts = []
            for i in range(1, 5):
                text, url = g(f"opt{i}"), g(f"optimg{i}")
                has = (k + f"optfile{i}") in file_keys or bool(url)
                if text or has:
                    opts.append({"text": text, "img": None, "_file": k + f"optfile{i}", "_imgurl": url, "_n": i})
            correct = next((j for j, o in enumerate(opts) if str(o["_n"]) == g("correct")), None)
            d["options"], d["correct"], d["reward"] = opts, correct, g("reward")
            done = bool(body and len(opts) >= 2 and correct is not None)
        else:
            done = False
        if not done:
            door["auto"] = 1
            d["pending"] = True
            if t in ("numero", "acertijo", "test", "cancion", "video") or (t in ("foto", "puzzle") and not has_media):
                door["type"] = "carta"
        doors.append(door)
    return doors


def pending_doors(doors: list[dict]) -> list[dict]:
    return [d for d in doors if d["data"].get("pending")]


def parse_number(value) -> int | None:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 10 else None


# ---------------------------------------------------------------- lo que ve quien abre

def media_url(cal_id: str, door_or_name) -> str | None:
    name = door_or_name.get("media") if isinstance(door_or_name, dict) else door_or_name
    return f"/m/{cal_id}/{name}" if name else None


def door_images(door: dict) -> list[str]:
    """Nombres de las fotos de una puerta (la principal y las de tipo stories)."""
    names = []
    if door.get("media") and door["data"].get("media_kind") == "image":
        names.append(door["media"])
    names += door["data"].get("photos", [])
    return names


def door_files(door: dict) -> list[str]:
    """Todos los archivos de una puerta, para servirlos o borrarlos."""
    names = [door["media"]] if door.get("media") else []
    names += door["data"].get("photos", [])
    names += [o["img"] for o in door["data"].get("options", []) if o.get("img")]
    return names


def public_door(cal, door: dict, all_doors: list[dict], now: datetime | None = None, preview: bool = False,
                responses: list[dict] | None = None) -> dict:
    """Contenido de una puerta ya abierta. Nunca incluye respuestas de acertijos ni números secretos
    que todavía no se han jugado."""
    d = door["data"]
    responses = responses or []
    if d.get("pending"):
        return {"day": door["day"], "type": "pendiente", "title": "Todavía se está envolviendo", "body": "",
                "media": None, "media_kind": None, "reveal": "normal", "gesture": "ninguno", "sticker": sticker(door["day"])}
    out = {
        "day": door["day"],
        "type": door["type"],
        "title": door["title"],
        "body": door["body"],
        "media": media_url(cal["id"], door),
        "media_kind": d.get("media_kind"),
        "reveal": reveal(door),
        "gesture": gesture(door),
        "sticker": sticker(door["day"]),
    }
    t = door["type"]
    if t == "cancion":
        out["url"] = d.get("url", "")
        out["embed"] = song_embed(d.get("url", ""))
    elif t in ("vale", "rasca"):
        out["redeemed_at"] = door.get("redeemed_at")
    elif t == "fotos":
        out["photos"] = [media_url(cal["id"], n) for n in d.get("photos", [])]
    elif t == "video":
        out["url"] = d.get("url", "")
        out["embed"] = song_embed(d.get("url", ""))
    elif t == "test":
        choice = next((r for r in responses if r["kind"] == "test"), None)
        out["options"] = [{"text": o.get("text", ""), "img": media_url(cal["id"], o.get("img"))} for o in d.get("options", [])]
        out["played"] = choice is not None
        if choice:
            out["choice"] = int(choice["text"])
            out["correct"] = d.get("correct")
            out["reward"] = d.get("reward", "")
    elif t == "acertijo":
        out["hint"] = d.get("hint", "")
        out["solved"] = bool(door.get("solved_at"))
        if out["solved"]:
            out["reward"] = d.get("reward", "")
        else:
            out["media"] = None  # la imagen de premio solo tras acertar
            out["media_kind"] = None
    elif t == "numero":
        guess = next((r for r in responses if r["kind"] == "numero"), None)
        out["played"] = guess is not None
        if guess:
            out["guess"] = int(guess["text"])
            out["secret"] = d.get("number")
            out["reward"] = d.get("reward", "")
        else:
            out["media"] = None
            out["media_kind"] = None
    elif t == "mision":
        out["responses"] = [{"text": r["text"], "media": media_url(cal["id"], r["media"]), "at": r["created_at"]}
                            for r in responses if r["kind"] in ("texto", "foto")]
    elif t == "final":
        gallery = []
        for o in all_doors:
            if o["day"] >= door["day"] or o["type"] in ("acertijo", "numero"):
                continue
            if not (preview or is_unlocked(cal, o["day"], now)):
                continue
            for name in door_images(o):
                gallery.append({"src": media_url(cal["id"], name), "day": o["day"], "title": o["title"]})
        out["gallery"] = gallery
    return out


def check_riddle(door: dict, answer: str) -> bool:
    from .security import normalize

    given = normalize(answer)
    return bool(given) and any(given == normalize(x) for x in door["data"].get("answers", []))
