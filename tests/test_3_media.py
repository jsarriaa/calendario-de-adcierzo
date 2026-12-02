"""Parte 3: subida de archivos."""
import asyncio
import io

import pytest
from PIL import Image

from app import config, media


class FakeUpload:
    def __init__(self, filename, content_type, data):
        self.filename, self.content_type, self._buf = filename, content_type, io.BytesIO(data)

    async def read(self, n=-1):
        return self._buf.read(n)


def jpeg_with_gps(size=(3000, 2000)) -> bytes:
    img = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (41.0, 39.0, 0.0)}  # bloque GPS
    exif[0x0112] = 6  # orientación: girada 90º
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    return out.getvalue()


def save(name, ct, data):
    return asyncio.run(media.save_upload("cal1", FakeUpload(name, ct, data)))


def test_image_resized_rotated_and_stripped():
    raw = jpeg_with_gps()
    assert b"Exif" in raw
    name, kind = save("IMG_0001.JPG", "image/jpeg", raw)
    assert kind == "image" and name.endswith(".jpg")
    p = media.path_for("cal1", name)
    img = Image.open(p)
    assert max(img.size) == media.MAX_SIDE
    assert img.size[1] > img.size[0]  # se ha aplicado la rotación
    assert not img.getexif()  # sin metadatos


def test_png_with_alpha_kept_as_png():
    out = io.BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(out, "PNG")
    name, kind = save("x.png", "image/png", out.getvalue())
    assert name.endswith(".png")


def test_audio_and_video():
    assert save("nota.m4a", "audio/mp4", b"fake")[1] == "audio"
    assert save("grab.webm", "audio/webm", b"fake")[1] == "audio"
    assert save("clip.mov", "video/quicktime", b"fake")[1] == "video"
    assert save("clip.webm", "video/webm", b"fake")[1] == "video"


def test_rejects_bad_files():
    with pytest.raises(media.MediaError):
        save("virus.exe", "application/octet-stream", b"MZ")
    with pytest.raises(media.MediaError):
        save("rota.jpg", "image/jpeg", b"no soy una imagen")
    with pytest.raises(media.MediaError):
        save("vacio.mp3", "audio/mpeg", b"")


def test_size_limit(monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 1)
    with pytest.raises(media.MediaError, match="supera"):
        save("big.mp4", "video/mp4", b"0" * (1024 * 1024 + 1))


def test_path_traversal_blocked():
    assert media.path_for("cal1", "../../secret.key") is None
    assert media.path_for("cal1", "abc.jpg") is None


def test_delete():
    name, _ = save("n.mp3", "audio/mpeg", b"x")
    media.delete("cal1", name)
    assert media.path_for("cal1", name) is None
