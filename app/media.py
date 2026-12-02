"""Subida y guardado de fotos, audios y vídeos."""
import io
import re
import secrets
import shutil
from pathlib import Path

from PIL import Image, ImageOps

from . import config

IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "gif", "heic", "heif"}
AUDIO_EXT = {"mp3", "m4a", "aac", "ogg", "oga", "opus", "wav", "webm"}
VIDEO_EXT = {"mp4", "m4v", "mov", "webm"}

MIME = {
    "jpg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp",
    "mp3": "audio/mpeg", "m4a": "audio/mp4", "aac": "audio/aac", "ogg": "audio/ogg", "oga": "audio/ogg",
    "opus": "audio/ogg", "wav": "audio/wav", "webm": "video/webm",
    "mp4": "video/mp4", "m4v": "video/mp4", "mov": "video/quicktime",
}
SAFE_NAME = re.compile(r"^[a-f0-9]{24}\.[a-z0-9]{2,4}$")
MAX_SIDE = 1800


class MediaError(ValueError):
    pass


def cal_dir(cal_id: str) -> Path:
    return config.UPLOAD_DIR / cal_id


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""


def classify(filename: str, content_type: str) -> tuple[str, str]:
    """Devuelve (tipo, extensión). tipo es image, audio o video."""
    ext = _ext(filename)
    ct = (content_type or "").lower()
    if ct.startswith("image/") or (ext in IMAGE_EXT and not ct.startswith(("audio/", "video/"))):
        return "image", ext
    if ext == "webm":
        return ("audio" if ct.startswith("audio/") else "video"), ext
    if ext in AUDIO_EXT or ct.startswith("audio/"):
        return "audio", ext if ext in AUDIO_EXT else "m4a"
    if ext in VIDEO_EXT or ct.startswith("video/"):
        return "video", ext if ext in VIDEO_EXT else "mp4"
    raise MediaError("Formato no soportado. Sube una foto, un audio o un vídeo.")


async def read_limited(upload) -> bytes:
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    buf = io.BytesIO()
    while chunk := await upload.read(1024 * 1024):
        buf.write(chunk)
        if buf.tell() > limit:
            raise MediaError(f"El archivo supera {config.MAX_UPLOAD_MB} MB.")
    return buf.getvalue()


def process_image(raw: bytes) -> tuple[bytes, str]:
    """Gira según EXIF, reduce tamaño y quita metadatos (ubicación GPS incluida)."""
    try:
        try:
            import pillow_heif  # opcional, para fotos HEIC de iPhone

            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception as e:
        raise MediaError("No he podido leer la imagen.") from e

    if img.format == "GIF" and getattr(img, "is_animated", False):
        return raw, "gif"  # los GIF animados se guardan tal cual (no llevan GPS)

    img = ImageOps.exif_transpose(img)
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img.convert("RGBA").save(out, "PNG", optimize=True)
        return out.getvalue(), "png"
    img.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    return out.getvalue(), "jpg"


async def save_upload(cal_id: str, upload) -> tuple[str, str]:
    """Guarda el archivo y devuelve (nombre, tipo)."""
    kind, ext = classify(upload.filename, upload.content_type)
    raw = await read_limited(upload)
    if not raw:
        raise MediaError("El archivo está vacío.")
    if kind == "image":
        raw, ext = process_image(raw)
    name = f"{secrets.token_hex(12)}.{ext}"
    d = cal_dir(cal_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(raw)
    return name, kind


def path_for(cal_id: str, name: str) -> Path | None:
    if not SAFE_NAME.match(name or ""):
        return None
    p = cal_dir(cal_id) / name
    return p if p.is_file() else None


def mime_for(name: str) -> str:
    return MIME.get(_ext(name), "application/octet-stream")


def delete(cal_id: str, name: str | None) -> None:
    if name and (p := path_for(cal_id, name)):
        p.unlink(missing_ok=True)


def delete_all(cal_id: str) -> None:
    shutil.rmtree(cal_dir(cal_id), ignore_errors=True)


# ---------------------------------------------------------------- imágenes desde un enlace de internet

ALLOW_PRIVATE_FETCH = False  # solo para los tests


def _check_host(url: str):
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise MediaError("El enlace tiene que empezar por http:// o https://")
    if ALLOW_PRIVATE_FETCH:
        return
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except OSError as e:
        raise MediaError("No encuentro esa web. Revisa el enlace.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise MediaError("Ese enlace no está permitido.")


def fetch_url(url: str) -> bytes:
    """Descarga un archivo de internet con límite de tamaño, sin llegar a la red local."""
    import urllib.request

    url = (url or "").strip()
    _check_host(url)

    class Redirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            _check_host(newurl)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(Redirects)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Adviento)", "Accept": "image/*,*/*;q=0.5"})
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    try:
        with opener.open(req, timeout=12) as resp:
            data = resp.read(limit + 1)
    except MediaError:
        raise
    except Exception as e:
        raise MediaError("No he podido descargar esa imagen. Prueba con otro enlace o súbela.") from e
    if len(data) > limit:
        raise MediaError(f"La imagen supera {config.MAX_UPLOAD_MB} MB.")
    return data


def save_image_from_url(cal_id: str, url: str) -> str:
    """Descarga una imagen, la procesa como una subida normal y devuelve su nombre."""
    raw, ext = process_image(fetch_url(url))
    name = f"{secrets.token_hex(12)}.{ext}"
    d = cal_dir(cal_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(raw)
    return name
