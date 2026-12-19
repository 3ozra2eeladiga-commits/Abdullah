"""Фото с сайта в формате .webp, а Инстаграм принимает только jpg/png — переводим в jpg."""
import io
import os
from functools import lru_cache

import requests

from . import config

try:
    from PIL import Image
except ImportError:  # pillow не установился — фото отдаём как есть (.webp)
    Image = None


@lru_cache(maxsize=200)
def jpeg_bytes(url):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    if Image is None:
        return r.content
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    img.thumbnail((1280, 1280))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


_FONT = os.path.join(os.path.dirname(__file__), "fonts", "DejaVuSans-Bold.ttf")   # шрифт в репозитории: на сервере
                                                                                  # системного может не быть


def _font(size):
    from PIL import ImageFont
    for f in (_FONT, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)       # Pillow ≥ 10.1
    except TypeError:
        return None


def _badge_color():
    """Цвет таблички с номером — из shop.json (photo_badge.color), чтобы было в стиле магазина."""
    c = (config.SHOP.get("photo_badge") or {}).get("color") or [92, 104, 72]
    return tuple(int(x) for x in c[:3])


def numbered_jpeg(url, n):
    """Фото букета с номером на табличке в стиле вывески магазина (для альбома в чате: клиент отвечает «2»):
    хаки-плашка, тонкая белая рамка внутри, крупная белая цифра."""
    return numbered_jpeg_bytes(jpeg_bytes(url), n)


def numbered_jpeg_bytes(data, n):
    if Image is None:
        return data
    from PIL import ImageDraw
    img = Image.open(io.BytesIO(data)).convert("RGBA")
    s = max(90, min(img.width, img.height) // 4)       # высота таблички (крупно — видно и в маленьком альбоме)
    w = int(s * (1.0 if n < 10 else 1.3))
    x = y = max(14, s // 5)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rad = max(6, s // 7)
    d.rounded_rectangle([x + 3, y + 4, x + w + 3, y + s + 4], radius=rad, fill=(0, 0, 0, 70))      # мягкая тень
    # Светлая табличка с хаки-рамкой и хаки-цифрой: заметна и на тёмных, и на пёстрых фото (Абдулла: «поярче»).
    d.rounded_rectangle([x, y, x + w, y + s], radius=rad, fill=(255, 255, 255, 250))
    m = max(5, s // 11)
    d.rounded_rectangle([x + m, y + m, x + w - m, y + s - m], radius=max(3, rad - m // 2),
                        outline=_badge_color() + (255,), width=max(3, s // 18))                  # рамка, как на вывеске
    txt = str(n)
    font = _font(int(s * 0.58))
    if font is None:
        return data                                    # нечем нарисовать цифру — лучше без таблички, чем пустая
    l, t, rr, b = d.textbbox((0, 0), txt, font=font)
    d.text((x + w / 2 - (rr - l) / 2 - l, y + s / 2 - (b - t) / 2 - t), txt, font=font, fill=_badge_color() + (255,))
    img = Image.alpha_composite(img, layer).convert("RGB")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def public_url(item):
    """Ссылка на jpg-версию фото на нашем сервере (её отдаёт app.py)."""
    return f"{config.PUBLIC_BASE_URL}/img/{item['code']}.jpg"


# Только публичные товарные фото. Ключ — полный URL, так что смена фото на сайте
# не оставляет прежний снимок у товара с тем же кодом.
_rose_photos = {}


def cached_rose(item):
    urls = item.get("images") or []
    return _rose_photos.get(urls[0]) if urls else None


def warm_roses(items):
    """Фоновая загрузка после синхронизации, без ожидания сообщения клиента."""
    import hashlib
    import tempfile
    from pathlib import Path
    from concurrent.futures import ThreadPoolExecutor

    if Image is None:
        return
    sources = {it["images"][0]:it["images"][:2] for it in items if it.get("images")}
    if not sources:
        return
    folder = None
    if config.DB_PATH != ":memory:":
        try:
            folder = Path(config.DB_PATH).resolve().parent / ".rose-photos"
            folder.mkdir(mode=0o700,exist_ok=True)
        except OSError:
            folder = None
    def path(url):
        return folder / (hashlib.sha256(url.encode()).hexdigest()+".jpg")

    for url in list(_rose_photos):
        if url not in sources:
            _rose_photos.pop(url,None)
    if folder:
        keep = {path(url) for url in sources}
        for url in sources:
            if url not in _rose_photos:
                try:
                    data = path(url).read_bytes()
                    if data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"):
                        _rose_photos[url] = data
                except OSError:
                    pass
        for file in folder.glob("*.jpg"):
            if file not in keep and len(file.stem)==64:
                try:
                    file.unlink()
                except OSError:
                    pass

    def prepare(key):
        for url in sources[key]:
            try:
                data = jpeg_bytes(url)
            except Exception:
                continue
            _rose_photos[key] = data
            if folder:
                try:
                    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
                        tmp.write(data)
                    os.replace(tmp.name,path(key))
                except OSError:
                    pass
            break

    with ThreadPoolExecutor(max_workers=3,thread_name_prefix="rose-cache") as pool:
        list(pool.map(prepare,[url for url in sources if url not in _rose_photos]))
