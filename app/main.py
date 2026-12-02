"""Servidor web: cuestionario, editor, calendario y API de puertas."""
import json
import random
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config, db, logic, media, prompts, security

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Adviento", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
templates.env.globals.update(THEMES=logic.THEMES, DOOR_TYPES=logic.DOOR_TYPES, RELATIONS=logic.RELATIONS,
                             GESTURES=logic.GESTURES, REVEALS=logic.REVEALS, sticker=logic.sticker,
                             MAX_MB=config.MAX_UPLOAD_MB)

db.init()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    # no-referrer evita que el enlace secreto de edición se filtre a YouTube/Spotify
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    # En el cuestionario y el editor se permite ver imágenes de otras webs para previsualizar enlaces
    img = "'self' data: blob: https:" if request.url.path.startswith(("/nuevo", "/e/")) else "'self' data: blob:"
    resp.headers["Content-Security-Policy"] = (
        f"default-src 'self'; img-src {img}; media-src 'self' blob:; "
        "frame-src https://www.youtube-nocookie.com https://open.spotify.com; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    )
    if request.url.path.startswith(("/e/", "/m/", "/api/")):
        resp.headers["Cache-Control"] = "private, no-store"
    return resp


# ---------------------------------------------------------------- utilidades

def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def client_ip(request: Request) -> str:
    # Detrás de Tailscale Funnel / Cloudflare la IP real llega en cabeceras
    for h in ("cf-connecting-ip", "x-forwarded-for"):
        if v := request.headers.get(h):
            return v.split(",")[0].strip()
    return request.client.host if request.client else "?"


def editor_cookie(cal_id: str) -> str:
    return f"ed_{cal_id}"


def access_cookie(cal_id: str) -> str:
    return f"ac_{cal_id}"


def is_editor(request: Request, cal) -> bool:
    import hmac

    c = request.cookies.get(editor_cookie(cal["id"]))
    return bool(c) and hmac.compare_digest(c, cal["edit_token"])


def can_view(request: Request, cal) -> bool:
    return is_editor(request, cal) or security.access_cookie_ok(cal, request.cookies.get(access_cookie(cal["id"])))


def set_cookie(resp, name: str, value: str):
    resp.set_cookie(name, value, max_age=60 * 60 * 24 * 400, httponly=True, samesite="lax",
                    secure=config.SECURE_COOKIES, path="/")


def load_cal(conn, cal_id: str):
    cal = db.get_calendar(conn, cal_id)
    if not cal:
        raise HTTPException(404, "Este calendario no existe.")
    return cal


def load_by_token(conn, token: str):
    cal = db.get_calendar_by_token(conn, token)
    if not cal:
        raise HTTPException(404, "Este enlace de edición no es válido.")
    return cal


def default_start() -> str:
    today = date.today()
    year = today.year if (today.month, today.day) <= (12, 24) else today.year + 1
    return f"{year}-12-01"


def parse_start(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise HTTPException(400, "La fecha de inicio no es válida.")


def clamp_days(n: int) -> int:
    if not 1 <= n <= 31:
        raise HTTPException(400, "El calendario tiene que tener entre 1 y 31 puertas.")
    return n


def shuffled_order(cal_id: str, n: int) -> list[int]:
    """Orden de las puertas en la cuadrícula: desordenado como en los de verdad, pero fijo."""
    days = list(range(1, n + 1))
    random.Random(cal_id).shuffle(days)
    return days


def clean_data(data: dict) -> dict:
    """Quita los campos auxiliares del generador (los que empiezan por _)."""
    out = {k: v for k, v in data.items() if not k.startswith("_")}
    if "options" in out:
        out["options"] = [{"text": o.get("text", ""), "img": o.get("img")} for o in out["options"]]
    return out


def insert_doors(conn, cal_id: str, doors: list[dict]):
    """Inserta puertas nuevas (sin archivos)."""
    conn.executemany(
        "INSERT INTO doors (calendar_id, day, type, title, body, data, auto) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(cal_id, d["day"], d["type"], d["title"], d["body"], json.dumps(clean_data(d["data"]), ensure_ascii=False),
          d["auto"]) for d in doors],
    )


async def store_media(cal_id: str, upload=None, url: str = "", images_only: bool = True) -> tuple[str | None, str | None]:
    """Guarda un archivo subido o una imagen de un enlace. Devuelve (nombre, tipo) o lanza MediaError."""
    if upload is not None and getattr(upload, "filename", ""):
        name, kind = await media.save_upload(cal_id, upload)
        if images_only and kind != "image":
            media.delete(cal_id, name)
            raise media.MediaError("Aquí solo se pueden poner fotos.")
        return name, kind
    if url:
        from starlette.concurrency import run_in_threadpool

        return await run_in_threadpool(media.save_image_from_url, cal_id, url), "image"
    return None, None


# ---------------------------------------------------------------- portada y cuestionario

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, "home.html", {})


def quiz_boot(form: dict) -> dict:
    """Datos para que new.js monte las preguntas de cada día."""
    keep = ("type", "title", "q", "help", "day", "prio", "extra")
    return {
        "plans": {rel: [{k: p[k] for k in keep} for p in plist] for rel, plist in prompts.PROMPTS.items()},
        "ideas": {t: [{"title": a, "q": b} for a, b in ideas] for t, ideas in prompts.IDEAS.items()},
        "types": {t: logic.DOOR_TYPES[t] for t in prompts.QUIZ_TYPES},
        "form": {k: v for k, v in form.items() if k != "password"},
    }


@app.get("/nuevo", response_class=HTMLResponse)
def new_form(request: Request):
    return templates.TemplateResponse(request, "new.html", {
        "need_code": bool(config.INVITE_CODE), "default_start": default_start(), "error": None, "form": {},
        "qboot": quiz_boot({})})


@app.post("/nuevo")
async def new_create(request: Request):
    raw = await request.form()
    form = {k: v for k, v in raw.items() if isinstance(v, str)}
    files = {k: v for k, v in raw.items() if not isinstance(v, str) and getattr(v, "filename", "")}

    def fail(msg):
        return templates.TemplateResponse(request, "new.html", {
            "need_code": bool(config.INVITE_CODE), "default_start": default_start(), "error": msg, "form": form,
            "qboot": quiz_boot(form)}, status_code=400)

    if not security.create_limiter.allow(client_ip(request)):
        return fail("Demasiados calendarios creados desde aquí. Prueba dentro de un rato.")
    if config.INVITE_CODE and security.normalize(form.get("invite_code", "")) != security.normalize(config.INVITE_CODE):
        return fail("El código de invitación no es correcto.")
    sender, recipient = form.get("sender_name", "").strip(), form.get("recipient_name", "").strip()
    if not sender or not recipient:
        return fail("Escribe tu nombre y el de la persona que lo va a recibir.")
    try:
        num_days = clamp_days(int(form.get("num_days") or 24))
        start = parse_start(form.get("start_date") or default_start())
    except (ValueError, HTTPException) as e:
        return fail(getattr(e, "detail", "Revisa el número de puertas."))
    relation = form.get("relation") if form.get("relation") in logic.RELATIONS else "pareja"
    theme = form.get("theme") if form.get("theme") in logic.THEMES else "navidad"
    pw = form.get("password", "").strip()

    cal_id, token = security.new_id(), security.new_token()
    title = form.get("title", "").strip() or f"{num_days} regalos para {recipient}"
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO calendars (id, edit_token, sender_name, recipient_name, relation, title, intro, start_date,"
            " num_days, tz, theme, password_hash, password_hint, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cal_id, token, sender, recipient, relation, title, form.get("intro", "").strip(), start, num_days,
             config.DEFAULT_TZ, theme, security.hash_password(security.normalize(pw)) if pw else None,
             form.get("password_hint", "").strip(), now_utc()),
        )
        doors = logic.generate_doors(form, num_days, relation, set(files))
        insert_doors(conn, cal_id, doors)
        failed = 0
        for door in doors:  # fotos, vídeos e imágenes de enlaces que venían con las respuestas
            data, changed, main_name = door["data"], False, None
            try:
                main_name, kind = await store_media(cal_id, files.get(door["_file"]), door["_imgurl"],
                                                   images_only=door["type"] != "video")
                if main_name:
                    data["media_kind"], changed = kind, True
            except media.MediaError:
                failed += 1
            for opt in data.get("options", []):
                try:
                    opt["img"], _ = await store_media(cal_id, files.get(opt["_file"]), opt["_imgurl"])
                    changed = changed or bool(opt["img"])
                except media.MediaError:
                    failed += 1
            if changed:
                conn.execute("UPDATE doors SET media = COALESCE(?, media), data = ? WHERE calendar_id = ? AND day = ?",
                             (main_name, json.dumps(clean_data(data), ensure_ascii=False), cal_id, door["day"]))
        try:
            cover, _ = await store_media(cal_id, files.get("f_cover"), form.get("cover_url", "").strip())
            if cover:
                conn.execute("UPDATE calendars SET cover = ? WHERE id = ?", (cover, cal_id))
        except media.MediaError:
            failed += 1
    extra = (f"&error={failed}+archivo{'s' if failed > 1 else ''}+no+se+han+podido+guardar.+"
             "Revisa+las+puertas+pendientes" if failed else "")
    resp = RedirectResponse(f"/e/{token}?nuevo=1{extra}", status_code=303)
    set_cookie(resp, editor_cookie(cal_id), token)
    return resp


# ---------------------------------------------------------------- editor

@app.get("/e/{token}", response_class=HTMLResponse)
def edit(request: Request, token: str, nuevo: int = 0, error: str = ""):
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        doors = db.get_doors(conn, cal["id"])
        replies: dict[int, int] = {}
        for r in db.get_responses(conn, cal["id"]):
            replies[r["day"]] = replies.get(r["day"], 0) + 1
    base = config.PUBLIC_URL or str(request.base_url).rstrip("/")
    resp = templates.TemplateResponse(request, "edit.html", {
        "cal": cal, "doors": doors, "share_url": f"{base}/c/{cal['id']}", "edit_url": f"{base}/e/{token}",
        "nuevo": nuevo, "error": error, "replies": replies, "pending": logic.pending_doors(doors), "cover_url": logic.media_url(cal["id"], cal["cover"]), "unlocked": {d["day"]: logic.is_unlocked(cal, d["day"]) for d in doors},
        "unlock_at": {d["day"]: logic.unlock_at(cal, d["day"]) for d in doors}})
    set_cookie(resp, editor_cookie(cal["id"]), token)
    return resp


@app.post("/e/{token}/ajustes")
async def edit_settings(
    token: str,
    sender_name: str = Form(...), recipient_name: str = Form(...), title: str = Form(""), intro: str = Form(""),
    start_date: str = Form(...), num_days: int = Form(...), theme: str = Form("navidad"),
    password: str = Form(""), remove_password: str = Form(""), password_hint: str = Form(""),
    cover: UploadFile | None = File(None), remove_cover: str = Form(""),
):
    num_days = clamp_days(num_days)
    start = parse_start(start_date)
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        new_cover = cal["cover"]
        if remove_cover:
            media.delete(cal["id"], cal["cover"])
            new_cover = None
        if cover is not None and cover.filename:
            try:
                name, kind = await media.save_upload(cal["id"], cover)
            except media.MediaError as e:
                return RedirectResponse(f"/e/{token}?error={e}#ajustes", status_code=303)
            if kind != "image":
                media.delete(cal["id"], name)
                return RedirectResponse(f"/e/{token}?error=La+portada+tiene+que+ser+una+foto#ajustes", status_code=303)
            media.delete(cal["id"], cal["cover"])
            new_cover = name
        fields = {
            "sender_name": sender_name.strip() or cal["sender_name"],
            "recipient_name": recipient_name.strip() or cal["recipient_name"],
            "title": title.strip() or cal["title"], "intro": intro.strip(), "start_date": start,
            "num_days": num_days, "theme": theme if theme in logic.THEMES else cal["theme"],
            "password_hint": password_hint.strip(), "cover": new_cover,
        }
        if remove_password:
            fields["password_hash"] = None
        elif password.strip():
            fields["password_hash"] = security.hash_password(security.normalize(password))
        conn.execute(f"UPDATE calendars SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?",
                     (*fields.values(), cal["id"]))
        resize(conn, cal, num_days)
    return RedirectResponse(f"/e/{token}#ajustes", status_code=303)


def resize(conn, cal, n: int):
    """Cambia el número de puertas. El final se mueve siempre al último día."""
    old = cal["num_days"]
    if n == old:
        return
    cid = cal["id"]
    doors = {d["day"]: d for d in db.get_doors(conn, cid)}
    final = doors.get(old) if doors.get(old, {}).get("type") == "final" else None

    def drop(day):
        if day in doors:
            delete_door_files(conn, cid, doors[day])
            conn.execute("DELETE FROM doors WHERE calendar_id = ? AND day = ?", (cid, day))
            del doors[day]

    for day in range(n + 1, old + (0 if final else 1)):
        drop(day)
    if final:
        if n < old:
            drop(n)
        conn.execute("UPDATE doors SET day = ? WHERE calendar_id = ? AND day = ?", (n, cid, old))
        doors.pop(old, None)
        doors[n] = final
    fillers = [d for d in logic.generate_doors({}, n, cal["relation"]) if d["day"] not in doors]
    insert_doors(conn, cid, fillers)


def delete_responses(conn, cid: str, day: int | None = None):
    for r in db.get_responses(conn, cid, day):
        media.delete(cid, r["media"])
    if day is None:
        conn.execute("DELETE FROM responses WHERE calendar_id = ?", (cid,))
    else:
        conn.execute("DELETE FROM responses WHERE calendar_id = ? AND day = ?", (cid, day))


def delete_door_files(conn, cid: str, door: dict):
    for name in logic.door_files(door):
        media.delete(cid, name)
    delete_responses(conn, cid, door["day"])


@app.get("/e/{token}/d/{day}", response_class=HTMLResponse)
def edit_door(request: Request, token: str, day: int, error: str = ""):
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        door = db.get_door(conn, cal["id"], day)
        responses = db.get_responses(conn, cal["id"], day)
    if not door:
        raise HTTPException(404, "Esa puerta no existe.")
    return templates.TemplateResponse(request, "door_edit.html", {
        "cal": cal, "door": door, "media_url": logic.media_url(cal["id"], door), "error": error,
        "responses": [{**r, "url": logic.media_url(cal["id"], r["media"])} for r in responses],
        "photo_urls": [(n, logic.media_url(cal["id"], n)) for n in door["data"].get("photos", [])],
        "max_photos": logic.MAX_PHOTOS,
        "max_mb": config.MAX_UPLOAD_MB, "unlock_at": logic.unlock_at(cal, day)})


@app.post("/e/{token}/d/{day}")
async def save_door(
    token: str, day: int,
    type: str = Form(...), title: str = Form(""), body: str = Form(""), url: str = Form(""),
    answers: str = Form(""), hint: str = Form(""), reward: str = Form(""), reveal: str = Form("normal"),
    gesture: str = Form("auto"), number: str = Form(""), imgurl: str = Form(""), correct: str = Form(""),
    opt1: str = Form(""), opt2: str = Form(""), opt3: str = Form(""), opt4: str = Form(""),
    optimg1: str = Form(""), optimg2: str = Form(""), optimg3: str = Form(""), optimg4: str = Form(""),
    optfile1: UploadFile | None = File(None), optfile2: UploadFile | None = File(None),
    optfile3: UploadFile | None = File(None), optfile4: UploadFile | None = File(None),
    remove_optimg: list[str] = Form([]),
    remove_media: str = Form(""), file: UploadFile | None = File(None),
    photos: list[UploadFile] | None = File(None), remove_photos: list[str] = Form([]),
):
    if type not in logic.DOOR_TYPES:
        raise HTTPException(400, "Tipo de puerta desconocido.")
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        door = db.get_door(conn, cal["id"], day)
        if not door:
            raise HTTPException(404, "Esa puerta no existe.")
        if type == "final" and day != cal["num_days"]:
            return RedirectResponse(f"/e/{token}/d/{day}?error=El+gran+final+solo+puede+ir+en+la+última+puerta",
                                    status_code=303)
        def fail(msg):
            return RedirectResponse(f"/e/{token}/d/{day}?error={msg}", status_code=303)

        data = dict(door["data"])
        data.pop("pending", None)  # al guardarla ya está personalizada
        new_media = door["media"]
        if remove_media:
            media.delete(cal["id"], door["media"])
            new_media = None
            data.pop("media_kind", None)
        if (file is not None and file.filename) or imgurl.strip():
            try:
                name, kind = await store_media(cal["id"], file, imgurl.strip(), images_only=False)
            except media.MediaError as e:
                return fail(e)
            media.delete(cal["id"], door["media"])
            new_media, data["media_kind"] = name, kind
        # opciones del test
        old_opts = data.get("options", [])
        opts = []
        for i, (text, ourl, up) in enumerate(zip((opt1, opt2, opt3, opt4), (optimg1, optimg2, optimg3, optimg4),
                                                 (optfile1, optfile2, optfile3, optfile4)), start=1):
            img = old_opts[i - 1].get("img") if i - 1 < len(old_opts) else None
            if img and str(i) in remove_optimg:
                media.delete(cal["id"], img)
                img = None
            try:
                new_img, _ = await store_media(cal["id"], up, ourl.strip())
            except media.MediaError as e:
                return fail(f"Respuesta {i}: {e}")
            if new_img:
                media.delete(cal["id"], img)
                img = new_img
            opts.append({"text": text.strip(), "img": img})
        if type != "test":
            for o in opts:
                media.delete(cal["id"], o["img"])
            opts = []
        filled = [o for o in opts if o["text"] or o["img"]]
        for o in opts:
            if o not in filled:
                media.delete(cal["id"], o["img"])
        try:
            chosen = opts[int(correct) - 1] if correct else None
        except (ValueError, IndexError):
            chosen = None
        data["options"] = filled
        data["correct"] = filled.index(chosen) if chosen in filled else None
        # varias fotos (stories)
        kept = [n for n in data.get("photos", []) if n not in set(remove_photos)]
        for n in set(data.get("photos", [])) - set(kept):
            media.delete(cal["id"], n)
        for up in photos or []:
            if not up.filename:
                continue
            if len(kept) >= logic.MAX_PHOTOS:
                break
            try:
                name, kind = await media.save_upload(cal["id"], up)
            except media.MediaError as e:
                data["photos"] = kept
                conn.execute("UPDATE doors SET data = ? WHERE calendar_id = ? AND day = ?",
                             (json.dumps(data, ensure_ascii=False), cal["id"], day))
                return fail(e)
            if kind != "image":
                media.delete(cal["id"], name)
                continue
            kept.append(name)
        if type != "fotos":
            for n in kept:
                media.delete(cal["id"], n)
            kept = []
        data["photos"] = kept
        data.pop("scratch", None)
        data["reveal"] = reveal if reveal in logic.REVEALS else "normal"
        data["gesture"] = gesture if gesture in logic.GESTURES else "auto"
        n = logic.parse_number(number)
        data["number"] = n
        data["url"] = url.strip()
        data["hint"] = hint.strip()
        data["reward"] = reward.strip()
        data["answers"] = [a.strip() for a in answers.split("|") if a.strip()]
        if type == "acertijo" and not data["answers"]:
            return fail("Un acertijo necesita al menos una respuesta")
        if type == "numero" and not n:
            return fail("Elige el número secreto, del 1 al 10")
        if type == "puzzle" and not (new_media and data.get("media_kind") == "image"):
            return fail("Un puzzle necesita una foto")
        if type == "fotos" and not kept:
            return fail("Sube al menos una foto")
        if type == "test" and (len(filled) < 2 or data["correct"] is None):
            return fail("Un test necesita al menos dos respuestas y marcar la correcta")
        conn.execute(
            "UPDATE doors SET type = ?, title = ?, body = ?, media = ?, data = ?, auto = 0"
            " WHERE calendar_id = ? AND day = ?",
            (type, title.strip(), body.strip(), new_media, json.dumps(data, ensure_ascii=False), cal["id"], day),
        )
    return RedirectResponse(f"/e/{token}#puerta-{day}", status_code=303)


@app.post("/e/{token}/reiniciar")
def reset_progress(token: str):
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        conn.execute("UPDATE doors SET opened_at = NULL, solved_at = NULL, redeemed_at = NULL WHERE calendar_id = ?",
                     (cal["id"],))
        delete_responses(conn, cal["id"])
    return RedirectResponse(f"/e/{token}#ajustes", status_code=303)


@app.post("/e/{token}/borrar")
def delete_calendar(token: str, confirm: str = Form("")):
    with db.tx() as conn:
        cal = load_by_token(conn, token)
        if confirm.strip().lower() != "borrar":
            return RedirectResponse(f"/e/{token}#ajustes", status_code=303)
        conn.execute("DELETE FROM calendars WHERE id = ?", (cal["id"],))
    media.delete_all(cal["id"])
    return RedirectResponse("/?borrado=1", status_code=303)


# ---------------------------------------------------------------- calendario (quien lo recibe)

@app.get("/c/{cal_id}", response_class=HTMLResponse)
def view(request: Request, cal_id: str, preview: int = 0):
    with db.tx() as conn:
        cal = load_cal(conn, cal_id)
        doors = db.get_doors(conn, cal_id)
    editor = is_editor(request, cal)
    if not can_view(request, cal):
        return templates.TemplateResponse(request, "gate.html", {"cal": cal, "error": None})
    preview = bool(preview and editor)
    now = logic.now_in(cal)
    state = [{
        "day": d["day"],
        "unlocked": preview or logic.is_unlocked(cal, d["day"], now),
        "opened": bool(d["opened_at"]),
        "unlock_at": logic.unlock_at(cal, d["day"]).isoformat(),
        "sticker": logic.sticker(d["day"]),
        "final": d["type"] == "final",
    } for d in doors]
    nxt = None if preview else logic.next_unlock(cal, now)
    return templates.TemplateResponse(request, "view.html", {
        "cal": cal, "preview": preview, "editor": editor, "cover_url": logic.media_url(cal_id, cal["cover"]),
        "order": shuffled_order(cal_id, cal["num_days"]),
        "boot": {"id": cal_id, "preview": preview, "now": now.isoformat(), "doors": state,
                 "next": {"day": nxt[0], "at": nxt[1].isoformat()} if nxt else None,
                 "recipient": cal["recipient_name"], "sender": cal["sender_name"], "intro": cal["intro"]},
    })


@app.post("/c/{cal_id}/entrar")
def enter(request: Request, cal_id: str, password: str = Form("")):
    with db.tx() as conn:
        cal = load_cal(conn, cal_id)
    if not cal["password_hash"]:
        return RedirectResponse(f"/c/{cal_id}", status_code=303)
    if not security.password_limiter.allow(f"{client_ip(request)}:{cal_id}"):
        return templates.TemplateResponse(request, "gate.html", {
            "cal": cal, "error": "Demasiados intentos. Espera unos minutos y vuelve a probar."}, status_code=429)
    if not security.check_password(security.normalize(password), cal["password_hash"]):
        return templates.TemplateResponse(request, "gate.html", {
            "cal": cal, "error": "Esa no es. Prueba otra vez."}, status_code=401)
    resp = RedirectResponse(f"/c/{cal_id}", status_code=303)
    set_cookie(resp, access_cookie(cal_id), security.access_cookie_value(cal_id, cal["password_hash"]))
    return resp


def _door_for_api(request: Request, cal_id: str, day: int, preview: bool):
    conn = db.connect()
    cal = load_cal(conn, cal_id)
    if not can_view(request, cal):
        conn.close()
        raise HTTPException(401, "Necesitas la contraseña.")
    preview = preview and is_editor(request, cal)
    door = db.get_door(conn, cal_id, day)
    if not door:
        conn.close()
        raise HTTPException(404, "Esa puerta no existe.")
    if not preview and not logic.is_unlocked(cal, day):
        conn.close()
        raise HTTPException(403, "Todavía no. Esta puerta se abre más adelante.")
    return conn, cal, door, preview


@app.get("/api/c/{cal_id}/puerta/{day}")
def api_door(request: Request, cal_id: str, day: int, preview: int = 0):
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if not preview and not door["opened_at"]:
            conn.execute("UPDATE doors SET opened_at = ? WHERE calendar_id = ? AND day = ?", (now_utc(), cal_id, day))
            conn.commit()
        return logic.public_door(cal, door, db.get_doors(conn, cal_id), preview=preview,
                                 responses=db.get_responses(conn, cal_id, day))
    finally:
        conn.close()


@app.post("/api/c/{cal_id}/puerta/{day}/respuesta")
async def api_answer(request: Request, cal_id: str, day: int, preview: int = 0):
    payload = await request.json()
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if door["type"] != "acertijo":
            raise HTTPException(400, "Esta puerta no es un acertijo.")
        if not security.riddle_limiter.allow(f"{client_ip(request)}:{cal_id}"):
            raise HTTPException(429, "Muchos intentos seguidos. Respira y prueba en un rato.")
        if not logic.check_riddle(door, str(payload.get("answer", ""))):
            return JSONResponse({"ok": False}, status_code=200)
        if not preview:
            conn.execute("UPDATE doors SET solved_at = COALESCE(solved_at, ?) WHERE calendar_id = ? AND day = ?",
                         (now_utc(), cal_id, day))
            conn.commit()
        door["solved_at"] = door["solved_at"] or now_utc()
        return {"ok": True, "door": logic.public_door(cal, door, db.get_doors(conn, cal_id), preview=preview)}
    finally:
        conn.close()


@app.post("/api/c/{cal_id}/puerta/{day}/canjear")
def api_redeem(request: Request, cal_id: str, day: int, preview: int = 0):
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if door["type"] not in ("vale", "rasca"):
            raise HTTPException(400, "Esta puerta no es un vale.")
        when = door["redeemed_at"] or now_utc()
        if not preview:
            conn.execute("UPDATE doors SET redeemed_at = ? WHERE calendar_id = ? AND day = ?", (when, cal_id, day))
            conn.commit()
        return {"ok": True, "redeemed_at": when}
    finally:
        conn.close()


@app.post("/api/c/{cal_id}/puerta/{day}/numero")
async def api_number(request: Request, cal_id: str, day: int, preview: int = 0):
    payload = await request.json()
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if door["type"] != "numero":
            raise HTTPException(400, "Esta puerta no es un número secreto.")
        guess = logic.parse_number(payload.get("guess"))
        if not guess:
            raise HTTPException(400, "Elige un número del 1 al 10.")
        responses = db.get_responses(conn, cal_id, day)
        if not any(r["kind"] == "numero" for r in responses):  # solo cuenta la primera apuesta
            row = {"kind": "numero", "text": str(guess), "media": None, "created_at": now_utc()}
            if not preview:
                conn.execute("INSERT INTO responses (calendar_id, day, kind, text, created_at) VALUES (?, ?, ?, ?, ?)",
                             (cal_id, day, "numero", str(guess), row["created_at"]))
                conn.commit()
            responses.append(row)
        return logic.public_door(cal, door, [], preview=preview, responses=responses)
    finally:
        conn.close()


@app.post("/api/c/{cal_id}/puerta/{day}/mision")
async def api_mission(request: Request, cal_id: str, day: int, preview: int = 0,
                      text: str = Form(""), file: UploadFile | None = File(None)):
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if door["type"] != "mision":
            raise HTTPException(400, "Esta puerta no es una misión.")
        if not security.riddle_limiter.allow(f"{client_ip(request)}:{cal_id}"):
            raise HTTPException(429, "Muchos envíos seguidos. Prueba en un rato.")
        text = text.strip()[:2000]
        has_file = file is not None and bool(file.filename)
        if not text and not has_file:
            raise HTTPException(400, "Escribe algo o adjunta una foto.")
        responses = db.get_responses(conn, cal_id, day)
        if len(responses) >= logic.MAX_RESPONSES:
            raise HTTPException(400, "Ya has enviado todo lo que cabe en esta puerta.")
        name = None
        if has_file and not preview:
            try:
                name, kind = await media.save_upload(cal_id, file)
            except media.MediaError as e:
                raise HTTPException(400, str(e))
            if kind != "image":
                media.delete(cal_id, name)
                raise HTTPException(400, "Solo se pueden enviar fotos.")
        row = {"kind": "foto" if has_file else "texto", "text": text, "media": name, "created_at": now_utc()}
        if not preview:
            conn.execute("INSERT INTO responses (calendar_id, day, kind, text, media, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (cal_id, day, row["kind"], text, name, row["created_at"]))
            conn.commit()
        responses.append(row)
        return logic.public_door(cal, door, [], preview=preview, responses=responses)
    finally:
        conn.close()


@app.post("/api/c/{cal_id}/puerta/{day}/test")
async def api_test(request: Request, cal_id: str, day: int, preview: int = 0):
    payload = await request.json()
    conn, cal, door, preview = _door_for_api(request, cal_id, day, bool(preview))
    try:
        if door["type"] != "test":
            raise HTTPException(400, "Esta puerta no es un test.")
        try:
            choice = int(payload.get("choice"))
        except (TypeError, ValueError):
            choice = -1
        if not 0 <= choice < len(door["data"].get("options", [])):
            raise HTTPException(400, "Elige una de las respuestas.")
        responses = db.get_responses(conn, cal_id, day)
        if not any(r["kind"] == "test" for r in responses):  # solo cuenta la primera
            row = {"kind": "test", "text": str(choice), "media": None, "created_at": now_utc()}
            if not preview:
                conn.execute("INSERT INTO responses (calendar_id, day, kind, text, created_at) VALUES (?, ?, ?, ?, ?)",
                             (cal_id, day, "test", str(choice), row["created_at"]))
                conn.commit()
            responses.append(row)
        return logic.public_door(cal, door, [], preview=preview, responses=responses)
    finally:
        conn.close()


def media_owner(conn, cal, name: str):
    """Qué es un archivo: ('cover', None), ('door', puerta), ('response', puerta) o None."""
    if cal["cover"] == name:
        return "cover", None
    for door in db.get_doors(conn, cal["id"]):
        if name in logic.door_files(door):
            return "door", door
    r = conn.execute("SELECT day FROM responses WHERE calendar_id = ? AND media = ?", (cal["id"], name)).fetchone()
    if r:
        return "response", db.get_door(conn, cal["id"], r["day"])
    return None


@app.get("/m/{cal_id}/{name}")
def serve_media(request: Request, cal_id: str, name: str):
    with db.tx() as conn:
        cal = load_cal(conn, cal_id)
        owner = media_owner(conn, cal, name)
        played = owner and owner[0] == "door" and owner[1]["type"] == "numero" and any(
            r["kind"] == "numero" for r in db.get_responses(conn, cal_id, owner[1]["day"]))
    path = media.path_for(cal_id, name)
    if not owner or not path:
        raise HTTPException(404)
    if not is_editor(request, cal):
        kind, door = owner
        if not can_view(request, cal):
            raise HTTPException(403)
        if kind == "door":
            if not logic.is_unlocked(cal, door["day"]):
                raise HTTPException(403)
            if door["type"] == "acertijo" and not door["solved_at"]:
                raise HTTPException(403)
            if door["type"] == "numero" and not played:
                raise HTTPException(403)
    return FileResponse(path, media_type=media.mime_for(name))


@app.get("/salud")
def health():
    return {"ok": True}


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if request.url.path.startswith(("/api/", "/m/")):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)
    return templates.TemplateResponse(request, "error.html", {"message": exc.detail, "status": exc.status_code},
                                      status_code=exc.status_code)
