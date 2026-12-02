"""Parte 1: base de datos y seguridad."""
from app import db, security


def test_schema_and_cascade():
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO calendars (id, edit_token, sender_name, recipient_name, title, start_date, tz, created_at)"
            " VALUES ('abc', 'tok', 'Joan', 'Ana', 't', '2026-12-01', 'Europe/Madrid', 'now')"
        )
        conn.execute("INSERT INTO doors (calendar_id, day, type, data) VALUES ('abc', 1, 'carta', '{\"x\": 1}')")
    with db.tx() as conn:
        assert db.get_calendar_by_token(conn, "tok")["id"] == "abc"
        assert db.get_door(conn, "abc", 1)["data"] == {"x": 1}
        conn.execute("DELETE FROM calendars WHERE id = 'abc'")
    with db.tx() as conn:
        assert db.get_doors(conn, "abc") == []


def test_password_hashing():
    h = security.hash_password("01062023")
    assert security.check_password("01062023", h)
    assert not security.check_password("01062024", h)
    assert not security.check_password("x", "basura")


def test_normalize():
    assert security.normalize("  Zaragoza  ") == security.normalize("zaragoza")
    assert security.normalize("Canción") == "cancion"
    assert security.normalize("el   Pilar") == "el pilar"


def test_access_cookie():
    cal_open = {"id": "a", "password_hash": None}
    assert security.access_cookie_ok(cal_open, None)
    cal = {"id": "a", "password_hash": "h1"}
    good = security.access_cookie_value("a", "h1")
    assert security.access_cookie_ok(cal, good)
    assert not security.access_cookie_ok(cal, None)
    assert not security.access_cookie_ok(cal, "mal")
    # Cambiar la contraseña invalida las cookies antiguas
    assert not security.access_cookie_ok({"id": "a", "password_hash": "h2"}, good)


def test_ids_are_unique_and_safe():
    ids = {security.new_id() for _ in range(500)}
    assert len(ids) == 500
    assert all(i.isalnum() for i in ids)


def test_rate_limiter():
    rl = security.RateLimiter(limit=3, window=60)
    assert [rl.allow("k") for _ in range(4)] == [True, True, True, False]
    assert rl.allow("otra")
