"""Parte 2: fechas de apertura, generador y contenido público."""
from datetime import datetime
from zoneinfo import ZoneInfo

from app import logic

MAD = ZoneInfo("Europe/Madrid")
CAL = {"id": "abc", "start_date": "2026-12-01", "num_days": 24, "tz": "Europe/Madrid"}


def test_unlock_at_midnight_madrid():
    assert logic.unlock_at(CAL, 1) == datetime(2026, 12, 1, 0, 0, tzinfo=MAD)
    assert logic.unlock_at(CAL, 24) == datetime(2026, 12, 24, 0, 0, tzinfo=MAD)


def test_is_unlocked_boundaries():
    just_before = datetime(2026, 12, 1, 23, 59, 59, tzinfo=MAD)
    assert logic.is_unlocked(CAL, 1, just_before)
    assert not logic.is_unlocked(CAL, 2, just_before)
    # 23:30 UTC del 1 son las 00:30 del 2 en Madrid
    assert logic.is_unlocked(CAL, 2, datetime(2026, 12, 1, 23, 30, tzinfo=ZoneInfo("UTC")))


def test_late_start_opens_past_days():
    on_day5 = datetime(2026, 12, 5, 10, 0, tzinfo=MAD)
    assert all(logic.is_unlocked(CAL, d, on_day5) for d in range(1, 6))
    assert not logic.is_unlocked(CAL, 6, on_day5)


def test_next_unlock():
    day, t = logic.next_unlock(CAL, datetime(2026, 12, 2, 15, 0, tzinfo=MAD))
    assert day == 3 and t == datetime(2026, 12, 3, tzinfo=MAD)
    assert logic.next_unlock(CAL, datetime(2026, 12, 25, tzinfo=MAD)) is None


def test_song_embed():
    assert logic.song_embed("https://youtu.be/dQw4w9WgXcQ?si=x") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert logic.song_embed("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3").endswith("dQw4w9WgXcQ")
    assert logic.song_embed("https://open.spotify.com/intl-es/track/4uLU6hMCjMI75M1A2tKUQC?si=1") == \
        "https://open.spotify.com/embed/track/4uLU6hMCjMI75M1A2tKUQC"
    assert logic.song_embed("https://example.com/cancion") is None


FULL = {
    "recipient_name": "Ana", "story": "Nos conocimos en Zaragoza.", "song_url": "https://youtu.be/dQw4w9WgXcQ",
    "voucher": "Vale por una escapada", "riddle_q": "¿Dónde fue nuestra primera cita?",
    "riddle_a": "El Tubo | el tubo de Zaragoza", "riddle_hint": "Tapas", "secret": "Lloré con Coco.",
    "final_letter": "Te quiero.",
}


def test_generate_24_structure():
    doors = logic.generate_doors(FULL, 24)
    assert [d["day"] for d in doors] == list(range(1, 25))
    by = {d["day"]: d for d in doors}
    assert by[1]["title"] == "El día que empezó todo" and by[1]["auto"] == 0
    assert by[4]["type"] == "cancion"
    assert by[7]["type"] == "vale"
    assert by[10]["type"] == "acertijo" and by[10]["data"]["answers"] == ["El Tubo", "el tubo de Zaragoza"]
    assert by[15]["body"] == "Lloré con Coco."
    assert by[24]["type"] == "final" and by[24]["body"] == "Te quiero."
    assert by[2]["auto"] == 1


def test_generate_empty_answers_still_full():
    doors = logic.generate_doors({}, 24, "amistad")
    assert len(doors) == 24
    assert doors[-1]["type"] == "final"
    assert all(d["title"] for d in doors)


def test_generate_short_calendar_no_collisions():
    for n in (1, 3, 5, 7, 12, 31):
        doors = logic.generate_doors(FULL, n)
        assert [d["day"] for d in doors] == list(range(1, n + 1))
        assert doors[-1]["type"] == "final"


def _door(day, typ, **kw):
    return {"day": day, "type": typ, "title": "t", "body": "b", "media": kw.pop("media", None),
            "data": kw.pop("data", {}), "solved_at": kw.pop("solved_at", None), "redeemed_at": None}


def test_public_riddle_never_leaks_answer():
    d = _door(10, "acertijo", media="premio.jpg",
              data={"answers": ["tubo"], "hint": "tapas", "reward": "bien", "media_kind": "image"})
    out = logic.public_door(CAL, d, [d])
    assert "answers" not in str(out) and "tubo" not in str(out)
    assert out["media"] is None and "reward" not in out
    d["solved_at"] = "x"
    out = logic.public_door(CAL, d, [d])
    assert out["reward"] == "bien" and out["media"] == "/m/abc/premio.jpg"


def test_check_riddle():
    d = _door(1, "acertijo", data={"answers": ["El Tubo", "tubo"]})
    assert logic.check_riddle(d, "  el TUBO ")
    assert not logic.check_riddle(d, "")
    assert not logic.check_riddle(d, "pilar")


def test_final_gallery_only_unlocked_images():
    now = datetime(2026, 12, 24, 9, tzinfo=MAD)
    doors = [
        _door(2, "foto", media="a.jpg", data={"media_kind": "image"}),
        _door(3, "audio", media="b.mp3", data={"media_kind": "audio"}),
        _door(5, "acertijo", media="c.jpg", data={"media_kind": "image"}),
        _door(24, "final"),
    ]
    out = logic.public_door(CAL, doors[-1], doors, now)
    assert [g["day"] for g in out["gallery"]] == [2]
