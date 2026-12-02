"""Parte 5: tipos nuevos (fotos, puzzle, rasca, número secreto, misión), gestos, portada y pegatinas."""
import io
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from app import db, logic
from tests.test_4_server import FORM, clock, create, new_client, no_limits, png_bytes  # noqa: F401

MAD = ZoneInfo("Europe/Madrid")


@pytest.fixture
def late(clock):
    clock["t"] = datetime(2026, 12, 20, 10, tzinfo=MAD)
    return clock


def door(cid, day):
    with db.tx() as conn:
        return db.get_door(conn, cid, day)


def test_db_migration_adds_cover_column():
    with db.tx() as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(calendars)")}
    assert "cover" in cols
    db.init()  # se puede ejecutar dos veces sin error


def test_gestures_and_stickers():
    d = {"day": 1, "type": "carta", "data": {}}
    assert [logic.gesture({**d, "day": i}) for i in range(1, 6)] == ["lazo", "deslizar", "mantener", "toques", "lazo"]
    assert logic.gesture({**d, "data": {"gesture": "ninguno"}}) == "ninguno"
    assert logic.gesture({**d, "type": "final", "day": 7}) == "lazo"
    assert logic.sticker(1) != logic.sticker(2)
    assert logic.reveal({"data": {"scratch": True}}) == "rascar"  # calendarios antiguos


def test_generator_new_types():
    doors = logic.generate_doors({**FORM, "d3_type": "numero", "d3_body": "¿Del 1 al 10?", "d3_number": "7"}, 24)
    by = {d["day"]: d for d in doors}
    assert by[3]["type"] == "numero" and by[3]["data"]["number"] == 7
    kinds = {d["type"] for d in logic.generate_doors({}, 24)}
    assert {"rasca", "mision", "vale", "carta"} <= kinds


def test_stories_upload_and_remove(late):
    ed = new_client()
    token, cid = create(ed)
    files = [("photos", (f"{i}.png", png_bytes(), "image/png")) for i in range(3)]
    r = ed.post(f"/e/{token}/d/5", data={"type": "fotos", "title": "Este año"}, files=files)
    assert r.status_code == 303 and "error" not in r.headers["location"]
    photos = door(cid, 5)["data"]["photos"]
    assert len(photos) == 3
    guest = new_client()
    out = guest.get(f"/api/c/{cid}/puerta/5").json()
    assert len(out["photos"]) == 3
    assert guest.get(out["photos"][0]).status_code == 200
    # Quitar una
    ed.post(f"/e/{token}/d/5", data={"type": "fotos", "title": "x", "remove_photos": [photos[0]]})
    assert door(cid, 5)["data"]["photos"] == photos[1:]
    assert guest.get(out["photos"][0]).status_code == 404
    # Sin fotos no se puede guardar como stories
    r = ed.post(f"/e/{token}/d/6", data={"type": "fotos"})
    assert "error" in r.headers["location"]
    # El final incluye las fotos de las stories
    clock_final = new_client().get(f"/api/c/{cid}/puerta/24")
    assert clock_final.status_code == 403  # aún no es 24
    gal = ed.get(f"/api/c/{cid}/puerta/24?preview=1").json()["gallery"]
    assert len(gal) == 2


def test_puzzle_needs_photo(late):
    ed = new_client()
    token, cid = create(ed)
    assert "error" in ed.post(f"/e/{token}/d/6", data={"type": "puzzle"}).headers["location"]
    r = ed.post(f"/e/{token}/d/6", data={"type": "puzzle", "body": "¿Lo reconoces?", "gesture": "mantener"},
                files={"file": ("p.png", png_bytes(), "image/png")})
    assert "error" not in r.headers["location"]
    out = new_client().get(f"/api/c/{cid}/puerta/6").json()
    assert out["type"] == "puzzle" and out["media"] and out["gesture"] == "mantener"


def test_rasca_redeem(late):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/8", data={"type": "rasca", "title": "Vale por una cena"})
    g = new_client()
    assert g.get(f"/api/c/{cid}/puerta/8").json()["redeemed_at"] is None
    assert g.post(f"/api/c/{cid}/puerta/8/canjear").json()["ok"]


def test_secret_number(late):
    ed = new_client()
    token, cid = create(ed)
    assert "error" in ed.post(f"/e/{token}/d/9", data={"type": "numero", "number": "11"}).headers["location"]
    ed.post(f"/e/{token}/d/9", data={"type": "numero", "body": "¿Cuánto te quiero?", "number": "10",
                                     "reward": "Más que eso"}, files={"file": ("p.png", png_bytes(), "image/png")})
    g = new_client()
    raw = g.get(f"/api/c/{cid}/puerta/9").text
    out = json.loads(raw)
    assert out["played"] is False and "secret" not in out and "Más que eso" not in raw and out["media"] is None
    pic = f"/m/{cid}/{door(cid, 9)['media']}"
    assert g.get(pic).status_code == 403
    assert g.post(f"/api/c/{cid}/puerta/9/numero", json={"guess": 0}).status_code == 400
    r = g.post(f"/api/c/{cid}/puerta/9/numero", json={"guess": 7}).json()
    assert r["guess"] == 7 and r["secret"] == 10 and r["reward"] == "Más que eso"
    # Solo cuenta la primera apuesta
    assert g.post(f"/api/c/{cid}/puerta/9/numero", json={"guess": 10}).json()["guess"] == 7
    assert g.get(pic).status_code == 200
    # El creador lo ve en el editor
    assert "7" in ed.get(f"/e/{token}/d/9").text


def test_mission_replies(late):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/11", data={"type": "mision", "body": "Mándame un selfie"})
    g = new_client()
    assert g.post(f"/api/c/{cid}/puerta/11/mision", data={"text": " "}).status_code == 400
    r = g.post(f"/api/c/{cid}/puerta/11/mision", data={"text": "¡Hecho!"},
               files={"file": ("selfie.png", png_bytes(), "image/png")})
    assert r.status_code == 200, r.text
    resp = r.json()["responses"]
    assert resp[0]["text"] == "¡Hecho!" and resp[0]["media"]
    assert g.get(resp[0]["media"]).status_code == 200  # ella ve su propia foto
    assert new_client().get(resp[0]["media"]).status_code == 200  # (calendario sin contraseña)
    r = g.post(f"/api/c/{cid}/puerta/11/mision", data={"text": "otra"}, files={"file": ("x.exe", b"MZ", "application/x")})
    assert r.status_code == 400
    page = ed.get(f"/e/{token}/d/11").text
    assert "¡Hecho!" in page
    assert "1 respuesta" in ed.get(f"/e/{token}").text
    # Vista previa del creador: no se guarda
    ed.post(f"/api/c/{cid}/puerta/11/mision?preview=1", data={"text": "prueba"})
    with db.tx() as conn:
        assert len(db.get_responses(conn, cid, 11)) == 1
    # Reiniciar borra las respuestas y sus fotos
    ed.post(f"/e/{token}/reiniciar")
    with db.tx() as conn:
        assert db.get_responses(conn, cid) == []
    assert ed.get(resp[0]["media"]).status_code == 404


def test_mission_limit(late):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/11", data={"type": "mision", "body": "Cuéntame"})
    g = new_client()
    for i in range(logic.MAX_RESPONSES):
        assert g.post(f"/api/c/{cid}/puerta/11/mision", data={"text": str(i)}).status_code == 200
    assert g.post(f"/api/c/{cid}/puerta/11/mision", data={"text": "más"}).status_code == 400


def test_cover_photo(clock):
    ed = new_client()
    token, cid = create(ed, password="clave")
    base = {"sender_name": "Joan", "recipient_name": "Ana", "start_date": "2026-12-01", "num_days": "24"}
    r = ed.post(f"/e/{token}/ajustes", data=base, files={"cover": ("c.png", png_bytes(), "image/png")})
    assert r.status_code == 303
    with db.tx() as conn:
        cover = db.get_calendar(conn, cid)["cover"]
    url = f"/m/{cid}/{cover}"
    g = new_client()
    assert g.get(url).status_code == 403  # sin contraseña, nada
    g.post(f"/c/{cid}/entrar", data={"password": "clave"})
    assert g.get(url).status_code == 200
    assert url in g.get(f"/c/{cid}").text
    r = ed.post(f"/e/{token}/ajustes", data=base, files={"cover": ("a.mp3", b"x", "audio/mpeg")})
    assert "error" in r.headers["location"]
    ed.post(f"/e/{token}/ajustes", data={**base, "remove_cover": "1"})
    assert g.get(url).status_code == 404


def test_boot_has_stickers(clock):
    ed = new_client()
    token, cid = create(ed)
    html = new_client().get(f"/c/{cid}").text
    boot = json.loads(re.search(r'id="boot">(.*?)</script>', html, re.S).group(1))
    assert boot["doors"][0]["sticker"] == logic.sticker(1)
    assert boot["doors"][-1]["final"] is True


def test_resize_drops_photos_and_responses(late):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/20", data={"type": "fotos"}, files=[("photos", ("a.png", png_bytes(), "image/png"))])
    name = door(cid, 20)["data"]["photos"][0]
    ed.post(f"/e/{token}/ajustes", data={"sender_name": "Joan", "recipient_name": "Ana",
                                         "start_date": "2026-12-01", "num_days": "10"})
    assert ed.get(f"/m/{cid}/{name}").status_code == 404
