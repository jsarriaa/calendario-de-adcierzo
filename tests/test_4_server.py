"""Parte 4: servidor web completo (cuestionario, editor, calendario, API, archivos)."""
import io
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import config, db, logic, main, security

MAD = ZoneInfo("Europe/Madrid")


@pytest.fixture
def clock(monkeypatch):
    """Reloj controlable: por defecto el 5 de diciembre de 2026 a las 10:00 en Madrid."""
    now = {"t": datetime(2026, 12, 5, 10, 0, tzinfo=MAD)}
    monkeypatch.setattr(logic, "now_in", lambda cal: now["t"].astimezone(ZoneInfo(cal["tz"])))
    orig = logic.is_unlocked
    monkeypatch.setattr(logic, "is_unlocked", lambda cal, day, n=None: orig(cal, day, n or now["t"]))
    return now


@pytest.fixture(autouse=True)
def no_limits(monkeypatch):
    for name in ("password_limiter", "riddle_limiter", "create_limiter"):
        monkeypatch.setattr(security, name, security.RateLimiter(10_000, 1))


def new_client():
    return TestClient(main.app, follow_redirects=False)


FORM = {
    "invite_code": "turron", "sender_name": "Joan", "recipient_name": "Ana", "relation": "pareja",
    "start_date": "2026-12-01", "num_days": "24", "theme": "navidad", "intro": "Hola amor",
    "d1_body": "Nos conocimos en Zaragoza.",
    "d10_type": "acertijo", "d10_body": "¿Primera cita?", "d10_answers": "El Tubo|tubo", "d10_hint": "Tapas",
    "d10_reward": "¡Bien!",
    "d7_type": "vale", "d7_body": "Vale por una escapada",
    "d4_type": "cancion", "d4_url": "https://youtu.be/dQw4w9WgXcQ",
    "d24_body": "Te quiero",
}


def create(client, **over):
    r = client.post("/nuevo", data={**FORM, **over})
    assert r.status_code == 303, r.text
    token = re.match(r"/e/([^?]+)", r.headers["location"]).group(1)
    with db.tx() as conn:
        cal = db.get_calendar_by_token(conn, token)
    return token, cal["id"]


def png_bytes():
    out = io.BytesIO()
    Image.new("RGB", (40, 30), (10, 120, 60)).save(out, "PNG")
    return out.getvalue()


# ---------------------------------------------------------------- páginas básicas

def test_pages_and_headers():
    c = new_client()
    r = c.get("/")
    assert r.status_code == 200 and "Crear un calendario" in r.text
    assert r.headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert c.get("/nuevo").status_code == 200
    assert c.get("/salud").json() == {"ok": True}
    assert c.get("/static/js/view.js").status_code == 200


def test_create_requires_invite_code():
    c = new_client()
    r = c.post("/nuevo", data={**FORM, "invite_code": "mal"})
    assert r.status_code == 400 and "código de invitación" in r.text
    r = c.post("/nuevo", data={**FORM, "recipient_name": ""})
    assert r.status_code == 400
    # El formulario conserva lo escrito
    assert "Nos conocimos en Zaragoza." in r.text


def test_create_and_editor(clock):
    c = new_client()
    token, cid = create(c)
    r = c.get(f"/e/{token}?nuevo=1")
    assert r.status_code == 200
    assert f"/c/{cid}" in r.text and "Guarda el enlace de edición" in r.text
    assert r.text.count('class="d"') == 24
    assert new_client().get("/e/token-falso").status_code == 404


# ---------------------------------------------------------------- calendario

def test_view_and_lock_by_date(clock):
    ed = new_client()
    token, cid = create(ed)
    guest = new_client()
    r = guest.get(f"/c/{cid}")
    assert r.status_code == 200
    boot = json.loads(re.search(r'id="boot">(.*?)</script>', r.text, re.S).group(1))
    assert [d["unlocked"] for d in boot["doors"]][:6] == [True] * 5 + [False]
    assert boot["next"]["day"] == 6
    # Puerta del futuro: el servidor no la entrega
    assert guest.get(f"/api/c/{cid}/puerta/6").status_code == 403
    assert guest.get(f"/api/c/{cid}/puerta/6?preview=1").status_code == 403
    # Puerta de hoy: sí, y queda marcada como abierta
    d1 = guest.get(f"/api/c/{cid}/puerta/1").json()
    assert d1["title"] == "El día que empezó todo"
    with db.tx() as conn:
        assert db.get_door(conn, cid, 1)["opened_at"]
    # El creador en vista previa ve todas y no marca nada
    d20 = ed.get(f"/api/c/{cid}/puerta/20?preview=1")
    assert d20.status_code == 200
    with db.tx() as conn:
        assert db.get_door(conn, cid, 20)["opened_at"] is None
    # Al día siguiente se abre la 6
    clock["t"] = datetime(2026, 12, 6, 0, 0, 1, tzinfo=MAD)
    assert guest.get(f"/api/c/{cid}/puerta/6").status_code == 200


def test_password_gate(clock):
    ed = new_client()
    token, cid = create(ed, password="0106 2023", password_hint="ddmm aaaa")
    guest = new_client()
    r = guest.get(f"/c/{cid}")
    assert "contraseña" in r.text and "Pista: ddmm aaaa" in r.text
    assert guest.get(f"/api/c/{cid}/puerta/1").status_code == 401
    assert guest.post(f"/c/{cid}/entrar", data={"password": "nope"}).status_code == 401
    r = guest.post(f"/c/{cid}/entrar", data={"password": "  0106   2023 "})
    assert r.status_code == 303
    assert guest.get(f"/api/c/{cid}/puerta/1").status_code == 200
    # El creador entra sin contraseña
    assert ed.get(f"/api/c/{cid}/puerta/1").status_code == 200
    # Cambiar la contraseña expulsa a quien tenía la antigua
    ed.post(f"/e/{token}/ajustes", data={"sender_name": "Joan", "recipient_name": "Ana", "start_date": "2026-12-01",
                                          "num_days": "24", "password": "nueva"})
    assert guest.get(f"/api/c/{cid}/puerta/1").status_code == 401


def test_riddle_never_leaks_and_solves(clock):
    clock["t"] = datetime(2026, 12, 20, tzinfo=MAD)
    ed = new_client()
    token, cid = create(ed)
    guest = new_client()
    raw = guest.get(f"/api/c/{cid}/puerta/10").text
    assert "Tubo" not in raw and "tubo" not in raw.lower().replace("¿primera cita?", "")
    assert json.loads(raw)["hint"] == "Tapas"
    r = guest.post(f"/api/c/{cid}/puerta/10/respuesta", json={"answer": "el pilar"}).json()
    assert r == {"ok": False}
    r = guest.post(f"/api/c/{cid}/puerta/10/respuesta", json={"answer": "  el TUBO"}).json()
    assert r["ok"] and r["door"]["reward"] == "¡Bien!"
    assert guest.get(f"/api/c/{cid}/puerta/10").json()["solved"] is True
    assert guest.post(f"/api/c/{cid}/puerta/1/respuesta", json={"answer": "x"}).status_code == 400


def test_voucher_redeem(clock):
    clock["t"] = datetime(2026, 12, 20, tzinfo=MAD)
    ed = new_client()
    token, cid = create(ed)
    guest = new_client()
    assert guest.get(f"/api/c/{cid}/puerta/7").json()["redeemed_at"] is None
    r = guest.post(f"/api/c/{cid}/puerta/7/canjear").json()
    assert r["ok"] and r["redeemed_at"]
    again = guest.post(f"/api/c/{cid}/puerta/7/canjear").json()
    assert again["redeemed_at"] == r["redeemed_at"]
    assert "canjeado" in ed.get(f"/e/{token}").text


# ---------------------------------------------------------------- editor de puertas y archivos

def test_edit_door_upload_and_media_access(clock):
    ed = new_client()
    token, cid = create(ed)
    r = ed.post(f"/e/{token}/d/12", data={"type": "foto", "title": "Nuestra foto", "body": "Pie", "reveal": "rascar"},
                files={"file": ("f.png", png_bytes(), "image/png")})
    assert r.status_code == 303
    with db.tx() as conn:
        door = db.get_door(conn, cid, 12)
    assert door["type"] == "foto" and door["auto"] == 0 and door["data"]["reveal"] == "rascar"
    url = f"/m/{cid}/{door['media']}"
    assert ed.get(url).status_code == 200  # el creador siempre
    guest = new_client()
    guest.get(f"/c/{cid}")
    assert guest.get(url).status_code == 403  # el día 12 aún no ha llegado
    clock["t"] = datetime(2026, 12, 12, 8, tzinfo=MAD)
    g = guest.get(url)
    assert g.status_code == 200 and g.headers["content-type"] == "image/jpeg"  # PNG opaco pasa a JPEG
    assert new_client().get(f"/m/{cid}/../secret.key").status_code == 404
    # Quitar el archivo lo borra del disco
    ed.post(f"/e/{token}/d/12", data={"type": "foto", "title": "x", "remove_media": "1"})
    assert ed.get(url).status_code == 404


def test_riddle_reward_image_hidden_until_solved(clock):
    clock["t"] = datetime(2026, 12, 20, tzinfo=MAD)
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/10", data={"type": "acertijo", "title": "A", "body": "¿?", "answers": "tubo"},
            files={"file": ("p.png", png_bytes(), "image/png")})
    with db.tx() as conn:
        url = f"/m/{cid}/{db.get_door(conn, cid, 10)['media']}"
    guest = new_client()
    assert guest.get(url).status_code == 403
    guest.post(f"/api/c/{cid}/puerta/10/respuesta", json={"answer": "tubo"})
    assert guest.get(url).status_code == 200


def test_door_validation(clock):
    ed = new_client()
    token, cid = create(ed)
    r = ed.post(f"/e/{token}/d/3", data={"type": "acertijo", "body": "¿?"})
    assert "respuesta" in r.headers["location"]
    r = ed.post(f"/e/{token}/d/3", data={"type": "final"})
    assert "error" in r.headers["location"]
    r = ed.post(f"/e/{token}/d/3", data={"type": "foto"}, files={"file": ("x.exe", b"MZ", "application/x-msdownload")})
    assert "error" in r.headers["location"]
    assert ed.post(f"/e/{token}/d/3", data={"type": "inventado"}).status_code == 400
    assert ed.get(f"/e/{token}/d/99").status_code == 404
    assert "Puerta 3" in ed.get(f"/e/{token}/d/3").text


def test_resize_keeps_final_last(clock):
    ed = new_client()
    token, cid = create(ed)
    base = {"sender_name": "Joan", "recipient_name": "Ana", "start_date": "2026-12-01"}
    ed.post(f"/e/{token}/ajustes", data={**base, "num_days": "10"})
    with db.tx() as conn:
        doors = db.get_doors(conn, cid)
    assert [d["day"] for d in doors] == list(range(1, 11))
    assert doors[-1]["type"] == "final" and doors[-1]["body"] == "Te quiero"
    ed.post(f"/e/{token}/ajustes", data={**base, "num_days": "12"})
    with db.tx() as conn:
        doors = db.get_doors(conn, cid)
        cal = db.get_calendar(conn, cid)
    assert [d["day"] for d in doors] == list(range(1, 13)) and cal["num_days"] == 12
    assert doors[-1]["type"] == "final" and sum(d["type"] == "final" for d in doors) == 1


def test_isolation_between_calendars(clock):
    a, b = new_client(), new_client()
    ta, ida = create(a)
    tb, idb = create(b, recipient_name="Lucía")
    # El creador de A no es editor de B
    assert a.get(f"/api/c/{idb}/puerta/20?preview=1").status_code == 403
    assert "Lucía" in b.get(f"/e/{tb}").text and "Lucía" not in a.get(f"/e/{ta}").text


def test_reset_and_delete(clock):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/2", data={"type": "foto", "title": "x"}, files={"file": ("f.png", png_bytes(), "image/png")})
    new_client().get(f"/api/c/{cid}/puerta/1")
    ed.post(f"/e/{token}/reiniciar")
    with db.tx() as conn:
        assert db.get_door(conn, cid, 1)["opened_at"] is None
    ed.post(f"/e/{token}/borrar", data={"confirm": "no"})
    assert ed.get(f"/e/{token}").status_code == 200
    r = ed.post(f"/e/{token}/borrar", data={"confirm": "Borrar"})
    assert r.headers["location"].startswith("/")
    assert ed.get(f"/e/{token}").status_code == 404
    assert not (config.UPLOAD_DIR / cid).exists()


def test_open_creation_without_invite(monkeypatch, clock):
    monkeypatch.setattr(config, "INVITE_CODE", "")
    c = new_client()
    assert "Código de invitación" not in c.get("/nuevo").text
    create(c, invite_code="")


def test_preview_final_gallery_shows_future_photos(clock):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/20", data={"type": "foto", "title": "x"}, files={"file": ("f.png", png_bytes(), "image/png")})
    assert len(ed.get(f"/api/c/{cid}/puerta/24?preview=1").json()["gallery"]) == 1
    clock["t"] = datetime(2026, 12, 24, tzinfo=MAD)
    assert len(new_client().get(f"/api/c/{cid}/puerta/24").json()["gallery"]) == 1
    clock["t"] = datetime(2026, 12, 19, tzinfo=MAD)
    assert new_client().get(f"/api/c/{cid}/puerta/24").status_code == 403
