"""Reglas del calendario: cuándo se abre cada puerta, cómo se genera desde el cuestionario
y qué se le envía a quien lo abre."""
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DOOR_TYPES = {
    "carta": "Carta / mensaje",
    "foto": "Foto",
    "audio": "Nota de voz",
    "video": "Vídeo",
    "cancion": "Canción (enlace)",
    "vale": "Vale canjeable",
    "acertijo": "Acertijo",
    "final": "Gran final",
}

THEMES = {
    "navidad": "Navidad clásica",
    "nieve": "Nieve (minimalista)",
    "romantico": "Romántico",
    "noche": "Noche estrellada",
}

RELATIONS = {"pareja": "Mi pareja", "amistad": "Un amigo o amiga", "familia": "Alguien de mi familia"}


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
        ("vale", "Vale por un desayuno en la cama", "Tú eliges el día. Yo pongo el café (y lo que haga falta)."),
        ("carta", "Una cosa que me encanta de ti", "Cómo te ríes cuando intentas no reírte. No cambies nunca."),
        ("vale", "Vale por un masaje", "Veinte minutos, sin prisas y sin mirar el móvil."),
        ("carta", "Reto del día", "Hoy mándame una foto de algo que te haya hecho sonreír."),
        ("vale", "Vale por una peli elegida por ti", "Sin quejas por mi parte. Palomitas incluidas."),
        ("carta", "Pequeño recuerdo", "¿Te acuerdas de la primera vez que nos reímos hasta llorar? Yo sí."),
        ("vale", "Vale por una cena sorpresa", "Yo cocino o yo invito. Tú solo apareces."),
        ("carta", "Plan para hoy", "Esta noche: manta, sofá y cero planes. Es una orden."),
        ("vale", "Vale por un abrazo de 30 segundos", "Canjeable en cualquier momento, sin aviso previo."),
        ("carta", "Algo que quiero hacer contigo", "Un viaje pequeño, aunque sea de un día. Tú eliges destino."),
        ("vale", "Vale por un 'tienes razón'", "Úsalo con cabeza, solo hay uno."),
        ("carta", "Mitad del camino", "Ya llevamos medio calendario. Lo mejor está por llegar."),
        ("vale", "Vale por un paseo sin rumbo", "Bufanda, chocolate caliente y a andar."),
        ("carta", "Pregunta del día", "Si pudiéramos repetir un día juntos, ¿cuál elegirías?"),
        ("vale", "Vale por librarte de una tarea", "La que menos te apetezca. Me la quedo yo."),
        ("carta", "Gracias", "Por aguantar mis manías y quererme igual."),
    ],
    "amistad": [
        ("vale", "Vale por un café a mi cuenta", "Cuando quieras y donde quieras."),
        ("carta", "Recuerdo compartido", "¿Te acuerdas de aquel plan que salió fatal y fue el mejor? Yo sí."),
        ("vale", "Vale por un favor sin preguntas", "Mudanzas incluidas (con moderación)."),
        ("carta", "Reto del día", "Mándame la canción que más hayas escuchado este año."),
        ("vale", "Vale por una tarde de juegos", "Tú pones el juego, yo las ganas de perder."),
        ("carta", "Pregunta del día", "¿Qué plan haríamos si mañana fuera fiesta?"),
        ("vale", "Vale por una peli elegida por ti", "Aunque sea mala. Sobre todo si es mala."),
        ("carta", "Gracias", "Por estar siempre, aunque no hablemos todos los días."),
    ],
    "familia": [
        ("vale", "Vale por una comida juntos", "Tú eliges el sitio."),
        ("carta", "Un recuerdo", "Hoy me he acordado de cuando era pequeño y me contabas historias."),
        ("vale", "Vale por una llamada larga", "Sin prisas, para contarnos todo."),
        ("carta", "Reto del día", "Busca una foto antigua de los dos y mándamela."),
        ("vale", "Vale por un recado hecho por mí", "El que menos te apetezca."),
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

    Estructura (en un calendario de 24): día 1 vuestra historia, día 4 vuestra canción,
    día 7 un vale, día 10 un acertijo, día 15 un secreto y el último día el gran final.
    El resto se rellena con ideas automáticas que el creador puede cambiar.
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

    # El final siempre ocupa el último día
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


# ---------------------------------------------------------------- lo que ve quien abre

def media_url(cal_id: str, door: dict) -> str | None:
    return f"/m/{cal_id}/{door['media']}" if door.get("media") else None


def public_door(cal, door: dict, all_doors: list[dict], now: datetime | None = None, preview: bool = False) -> dict:
    """Contenido de una puerta ya abierta. Nunca incluye las respuestas de los acertijos."""
    d = door["data"]
    out = {
        "day": door["day"],
        "type": door["type"],
        "title": door["title"],
        "body": door["body"],
        "media": media_url(cal["id"], door),
        "media_kind": d.get("media_kind"),
        "scratch": bool(d.get("scratch")),
    }
    if door["type"] == "cancion":
        out["url"] = d.get("url", "")
        out["embed"] = song_embed(d.get("url", ""))
    elif door["type"] == "vale":
        out["redeemed_at"] = door.get("redeemed_at")
    elif door["type"] == "acertijo":
        out["hint"] = d.get("hint", "")
        out["solved"] = bool(door.get("solved_at"))
        if out["solved"]:
            out["reward"] = d.get("reward", "")
        else:
            out["media"] = None  # la imagen de premio solo tras acertar
            out["media_kind"] = None
    elif door["type"] == "final":
        gallery = []
        for o in all_doors:
            if (o["day"] < door["day"] and o.get("media") and o["data"].get("media_kind") == "image"
                    and o["type"] != "acertijo" and (preview or is_unlocked(cal, o["day"], now))):
                gallery.append({"src": media_url(cal["id"], o), "day": o["day"], "title": o["title"]})
        out["gallery"] = gallery
    return out


def check_riddle(door: dict, answer: str) -> bool:
    from .security import normalize

    given = normalize(answer)
    return bool(given) and any(given == normalize(x) for x in door["data"].get("answers", []))
