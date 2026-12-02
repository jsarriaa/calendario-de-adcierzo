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

FILLERS = {
    "pareja": [
        ("rasca", "Vale por un desayuno en la cama", "Tú eliges el día. Yo pongo el café (y lo que haga falta)."),
        ("carta", "Una cosa que me encanta de ti", "Cómo te ríes cuando intentas no reírte. No cambies nunca."),
        ("mision", "Misión del día", "Hazte un selfie con cara de sorpresa y mándamelo. Quiero ver cómo estás ahora mismo."),
        ("vale", "Vale por un masaje", "Veinte minutos, sin prisas y sin mirar el móvil."),
        ("carta", "Pequeño recuerdo", "¿Te acuerdas de la primera vez que nos reímos hasta llorar? Yo sí."),
        ("rasca", "Vale por una peli elegida por ti", "Sin quejas por mi parte. Palomitas incluidas."),
        ("mision", "Misión del día", "Mándame una foto de algo que hoy te haya hecho sonreír."),
        ("vale", "Vale por una cena sorpresa", "Yo cocino o yo invito. Tú solo apareces."),
        ("carta", "Plan para hoy", "Esta noche: manta, sofá y cero planes. Es una orden."),
        ("rasca", "Vale por un abrazo de 30 segundos", "Canjeable en cualquier momento, sin aviso previo."),
        ("mision", "Pregunta del día", "Si pudiéramos repetir un día juntos, ¿cuál elegirías? Contéstame aquí."),
        ("carta", "Algo que quiero hacer contigo", "Un viaje pequeño, aunque sea de un día. Tú eliges destino."),
        ("vale", "Vale por un 'tienes razón'", "Úsalo con cabeza, solo hay uno."),
        ("carta", "Mitad del camino", "Ya llevamos medio calendario. Lo mejor está por llegar."),
        ("rasca", "Vale por un paseo sin rumbo", "Bufanda, chocolate caliente y a andar."),
        ("mision", "Misión del día", "Busca la foto más antigua que tengas de los dos y mándamela."),
        ("vale", "Vale por librarte de una tarea", "La que menos te apetezca. Me la quedo yo."),
        ("carta", "Gracias", "Por aguantar mis manías y quererme igual."),
    ],
    "amistad": [
        ("rasca", "Vale por un café a mi cuenta", "Cuando quieras y donde quieras."),
        ("carta", "Recuerdo compartido", "¿Te acuerdas de aquel plan que salió fatal y fue el mejor? Yo sí."),
        ("mision", "Misión del día", "Mándame la canción que más hayas escuchado este año."),
        ("vale", "Vale por un favor sin preguntas", "Mudanzas incluidas (con moderación)."),
        ("rasca", "Vale por una tarde de juegos", "Tú pones el juego, yo las ganas de perder."),
        ("mision", "Pregunta del día", "¿Qué plan haríamos si mañana fuera fiesta? Contéstame aquí."),
        ("vale", "Vale por una peli elegida por ti", "Aunque sea mala. Sobre todo si es mala."),
        ("carta", "Gracias", "Por estar siempre, aunque no hablemos todos los días."),
    ],
    "familia": [
        ("rasca", "Vale por una comida juntos", "Tú eliges el sitio."),
        ("carta", "Un recuerdo", "Hoy me he acordado de cuando era pequeño y me contabas historias."),
        ("vale", "Vale por una llamada larga", "Sin prisas, para contarnos todo."),
        ("mision", "Misión del día", "Busca una foto antigua de los dos y mándamela."),
        ("rasca", "Vale por un recado hecho por mí", "El que menos te apetezca."),
        ("carta", "Gracias", "Por todo lo que no siempre digo en voz alta."),
    ],
}


def _anchor_day(a24: int, n: int) -> int:
    """Sitúa un día pensado para 24 puertas en un calendario de n puertas."""
    if n <= 1:
        return 1
    return round((a24 - 1) * (n - 1) / 23) + 1


def generate_doors(answers: dict, num_days: int, relation: str = "pareja") -> list[dict]:
    """Convierte las respuestas del cuestionario en la lista de puertas inicial.

    Estructura (en un calendario de 24): día 1 vuestra historia, día 3 un número secreto, día 4
    vuestra canción, día 7 un vale, día 10 un acertijo, día 15 un secreto y el último día el gran
    final. El resto se rellena con ideas automáticas que el creador puede cambiar.
    """
    a = {k: (v or "").strip() if isinstance(v, str) else v for k, v in answers.items()}
    to = a.get("recipient_name") or "ti"
    doors: dict[int, dict] = {}

    def place(a24: int, door: dict):
        day = _anchor_day(a24, num_days)
        while day in doors and day < num_days:
            day += 1
        if day not in doors and day <= num_days:
            doors[day] = {"day": day, "auto": 0, "data": {}, "title": "", "body": "", **door}

    doors[num_days] = {
        "day": num_days, "type": "final", "auto": 0 if a.get("final_letter") else 1, "data": {},
        "title": "El gran final",
        "body": a.get("final_letter") or f"Hemos llegado al final, {to}. Gracias por abrir cada puerta conmigo.",
    }
    if a.get("story"):
        place(1, {"type": "carta", "title": "El día que empezó todo", "body": a["story"]})
    else:
        place(1, {"type": "carta", "title": "Empieza la cuenta atrás", "auto": 1,
                  "body": f"Cada día se abrirá una puerta nueva, {to}. Vuelve mañana."})
    number = parse_number(a.get("number"))
    if a.get("number_q") and number:
        place(3, {"type": "numero", "title": "Un número secreto", "body": a["number_q"],
                  "data": {"number": number, "reward": a.get("number_reward", "")}})
    if a.get("song_url"):
        place(4, {"type": "cancion", "title": "Nuestra canción", "body": a.get("song_note", ""),
                  "data": {"url": a["song_url"]}})
    if a.get("voucher"):
        place(7, {"type": "vale", "title": a["voucher"], "body": a.get("voucher_note", "")})
    if a.get("riddle_q") and a.get("riddle_a"):
        answers_list = [x.strip() for x in a["riddle_a"].split("|") if x.strip()]
        place(10, {"type": "acertijo", "title": "Acertijo", "body": a["riddle_q"],
                   "data": {"answers": answers_list, "hint": a.get("riddle_hint", ""),
                            "reward": a.get("riddle_reward") or "¡Correcto! Sabía que lo adivinarías."}})
    if a.get("secret"):
        place(15, {"type": "carta", "title": "Un secreto", "body": a["secret"]})

    pool = FILLERS.get(relation, FILLERS["pareja"])
    i = 0
    for day in range(1, num_days + 1):
        if day not in doors:
            t, title, body = pool[i % len(pool)]
            doors[day] = {"day": day, "type": t, "title": title, "body": body, "data": {}, "auto": 1}
            i += 1
    return [doors[d] for d in sorted(doors)]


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


def public_door(cal, door: dict, all_doors: list[dict], now: datetime | None = None, preview: bool = False,
                responses: list[dict] | None = None) -> dict:
    """Contenido de una puerta ya abierta. Nunca incluye respuestas de acertijos ni números secretos
    que todavía no se han jugado."""
    d = door["data"]
    responses = responses or []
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
