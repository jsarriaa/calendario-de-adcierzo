"""Parte 6: cuestionario por días, puertas pendientes, test tipo Kahoot e imágenes por enlace."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app import db, media
from tests.test_3_media import local_server  # noqa: F401
from tests.test_4_server import FORM, clock, create, new_client, no_limits, png_bytes  # noqa: F401

MAD = ZoneInfo("Europe/Madrid")


@pytest.fixture
def late(clock):
    clock["t"] = datetime(2026, 12, 20, 10, tzinfo=MAD)
    return clock


def door(cid, day):
    with db.tx() as conn:
        return db.get_door(conn, cid, day)


def test_questionnaire_page_has_plan():
    html = new_client().get("/nuevo").text
    boot = json.loads(html.split('id="qboot">')[1].split("</script>")[0])
    assert set(boot["plans"]) == {"pareja", "amistad", "familia"} and len(boot["plans"]["pareja"]) == 23
    assert "test" in boot["types"] and boot["ideas"]["test"]


def test_pending_doors_are_never_generic(late):
    ed = new_client()
    token, cid = create(ed)
    d2 = door(cid, 2)
    assert d2["data"]["pending"] and d2["body"] == ""
    out = new_client().get(f"/api/c/{cid}/puerta/2").json()
    assert out["type"] == "pendiente" and out["gesture"] == "ninguno"
    page = ed.get(f"/e/{token}").text
    assert "por completar" in page and "pendiente" in page
    # Completarla la quita de pendientes
    ed.post(f"/e/{token}/d/2", data={"type": "carta", "title": "Hola", "body": "Ya está"})
    assert not door(cid, 2)["data"].get("pending")
    assert new_client().get(f"/api/c/{cid}/puerta/2").json()["type"] == "carta"


def test_create_with_photos_and_tests(late):
    ed = new_client()
    form = {**FORM, "d14_type": "foto", "d18_type": "test", "d18_body": "¿Comida favorita?", "d18_opt1": "Pizza",
            "d18_opt2": "Sushi", "d18_correct": "2", "d18_reward": "¡Sushi siempre!"}
    files = [("d14_file", ("a.png", png_bytes(), "image/png")), ("d18_optfile1", ("p.png", png_bytes(), "image/png")),
             ("f_cover", ("c.png", png_bytes(), "image/png")), ("d1_file", ("x.exe", b"MZ", "application/x"))]
    r = ed.post("/nuevo", data=form, files=files)
    assert r.status_code == 303 and "1+archivo+no" in r.headers["location"]
    token = r.headers["location"].split("/e/")[1].split("?")[0]
    with db.tx() as conn:
        cal = db.get_calendar_by_token(conn, token)
    cid = cal["id"]
    assert cal["cover"]
    assert door(cid, 14)["media"] and not door(cid, 14)["data"].get("pending")
    t = door(cid, 18)
    assert t["type"] == "test" and t["data"]["correct"] == 1 and t["data"]["options"][0]["img"]
    assert "_file" not in json.dumps(t["data"])
    g = new_client()
    raw = g.get(f"/api/c/{cid}/puerta/18").text
    out = json.loads(raw)
    assert out["played"] is False and "correct" not in out and "Sushi siempre" not in raw
    assert g.get(out["options"][0]["img"]).status_code == 200
    assert g.post(f"/api/c/{cid}/puerta/18/test", json={"choice": 5}).status_code == 400
    r = g.post(f"/api/c/{cid}/puerta/18/test", json={"choice": 0}).json()
    assert r["choice"] == 0 and r["correct"] == 1 and r["reward"] == "¡Sushi siempre!"
    assert g.post(f"/api/c/{cid}/puerta/18/test", json={"choice": 1}).json()["choice"] == 0  # solo la primera
    assert "Eligió «Pizza»" in ed.get(f"/e/{token}/d/18").text


def test_editor_test_options(late):
    ed = new_client()
    token, cid = create(ed)
    r = ed.post(f"/e/{token}/d/6", data={"type": "test", "body": "¿?", "opt1": "A", "opt2": "", "opt3": "C", "correct": "3"},
                files={"optfile2": ("b.png", png_bytes(), "image/png")})
    assert "error" not in r.headers["location"]
    opts = door(cid, 6)["data"]["options"]
    assert [o["text"] for o in opts] == ["A", "", "C"] and opts[1]["img"] and door(cid, 6)["data"]["correct"] == 2
    img = opts[1]["img"]
    # Sin correcta: error
    assert "error" in ed.post(f"/e/{token}/d/6", data={"type": "test", "body": "¿?", "opt1": "A", "opt2": "B"}).headers["location"]
    # Quitar la imagen y cambiar de tipo borra los archivos
    ed.post(f"/e/{token}/d/6", data={"type": "carta", "body": "x"})
    assert media.path_for(cid, img) is None


def test_image_links(late, local_server):
    ed = new_client()
    token, cid = create(ed)
    r = ed.post(f"/e/{token}/d/3", data={"type": "foto", "title": "x", "imgurl": local_server + "/pic.png"})
    assert "error" not in r.headers["location"]
    assert door(cid, 3)["data"]["media_kind"] == "image"
    r = ed.post(f"/e/{token}/d/3", data={"type": "foto", "imgurl": local_server + "/nope.txt"})
    assert "error" in r.headers["location"]
    r = ed.post("/nuevo", data={**FORM, "d5_type": "puzzle", "d5_imgurl": local_server + "/pic.png",
                                "cover_url": local_server + "/pic.png"})
    t2 = r.headers["location"].split("/e/")[1].split("?")[0]
    with db.tx() as conn:
        cal = db.get_calendar_by_token(conn, t2)
        assert cal["cover"] and db.get_door(conn, cal["id"], 5)["media"]


def test_video_link(late):
    ed = new_client()
    token, cid = create(ed)
    ed.post(f"/e/{token}/d/8", data={"type": "video", "title": "Mira", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    out = new_client().get(f"/api/c/{cid}/puerta/8").json()
    assert out["embed"].endswith("dQw4w9WgXcQ")
