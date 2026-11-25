"""OGP画像(1200×630)を Pillow で生成。シェアカードと同じ見た目にそろえる。
フォントは環境ごとに探す(macOS: ヒラギノ / Ubuntu(GitHub Actions): fonts-noto-cjk)。"""
from __future__ import annotations
import os, unicodedata
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BG1, BG2, INK, SUB, ACC = (16, 42, 92), (31, 95, 191), (255, 255, 255), (205, 220, 245), (255, 196, 92)

def _candidates(weight):
    mac = "/System/Library/Fonts"
    names = {"bold": ["ヒラギノ角ゴシック W7.ttc", "ヒラギノ角ゴシック W6.ttc", "ヒラギノ角ゴシック W8.ttc"], "reg": ["ヒラギノ角ゴシック W4.ttc", "ヒラギノ角ゴシック W3.ttc"]}[weight]
    out = []
    if os.path.isdir(mac):
        files = {unicodedata.normalize("NFC", f): f for f in os.listdir(mac)}
        out += [os.path.join(mac, files[n]) for n in names if n in files]
    out += ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if weight == "bold" else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc" if weight == "bold" else "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"]
    return [p for p in out if os.path.exists(p)]

@lru_cache(maxsize=None)
def font(size, weight="bold"):
    for p in _candidates(weight):
        try: return ImageFont.truetype(p, size)
        except Exception: continue
    raise RuntimeError("日本語フォントが見つかりません(Ubuntuなら apt install fonts-noto-cjk)")

def _fit(draw, text, size, weight, max_w):
    while size > 20:
        f = font(size, weight)
        if draw.textlength(text, font=f) <= max_w: return f
        size -= 4
    return font(size, weight)

@lru_cache(maxsize=1)
def _bg():
    img = Image.new("RGB", (W, H), BG1); d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(BG1[i] * (1 - t) + BG2[i] * t) for i in range(3)))
    return img

def render_og(path: Path, kicker: str, big: str, sub: str = "", foot: str = "同世代くらべ", accent: bool | None = None):
    """同じ引数の画像は .cache/og から再利用する"""
    import hashlib, shutil
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(repr((kicker, big, sub, foot, bool(accent), 2)).encode()).hexdigest()[:16]
    cache = Path(__file__).resolve().parent.parent / ".cache" / "og" / f"{key}.png"
    if cache.exists():
        shutil.copyfile(cache, path); return path
    cache.parent.mkdir(parents=True, exist_ok=True)
    _draw(cache, kicker, big, sub, foot, accent); shutil.copyfile(cache, path); return path

def _draw(path, kicker, big, sub, foot, accent):
    img = _bg().copy(); d = ImageDraw.Draw(img); x = 80
    d.text((x, 90), kicker, font=_fit(d, kicker, 52, "bold", W - 160), fill=SUB)
    fb = _fit(d, big, 150, "bold", W - 160)
    d.text((x, 175), big, font=fb, fill=ACC if accent else INK)
    if sub:
        d.text((x, 395), sub, font=_fit(d, sub, 44, "reg", W - 160), fill=INK)
    d.line([(x, 520), (W - 80, 520)], fill=SUB, width=2)
    d.text((x, 545), foot, font=font(38, "bold"), fill=INK)
    note = "国税庁・厚生労働省の公的統計から推計"
    fn = font(28, "reg"); d.text((W - 80 - d.textlength(note, font=fn), 553), note, font=fn, fill=SUB)
    img.save(path, "PNG", optimize=True)
