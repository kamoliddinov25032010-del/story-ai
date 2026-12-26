"""Render the intro video the bot sends on /start: app/bot/media/intro.mp4.

Run from backend/:  python tools/make_intro_video.py
Needs Pillow and ffmpeg. Frames are piped straight into one ffmpeg encode (a single render).
The file is written under a temporary name and renamed only when ffmpeg exits 0.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
SCENE_SEC = 6.0
FADE = 0.5
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TOP = (16, 32, 84)
BOTTOM = (8, 12, 30)
ACCENT = (79, 209, 197)
WHITE = (255, 255, 255)
MUTED = (200, 214, 240)

# (step label, title, lines) — Uzbek, no emoji (the font has no emoji glyphs)
SCENES = [
    ("", "Story AI", ["Telegram Business uchun javobchi bot.", "Mijozlaringizga doim javob, siz esa ish bilan band."]),
    ("1", "Botni ulang", ["Telegram: Sozlamalar → Telegram Business → Chatbotlar.", "Botni tanlang va javob berish ruxsatini bering."]),
    ("2", "Bilim kiriting", ["Bot bilimi bo'limida narx, manzil, ish vaqti va aloqani yozing.", "Bot faqat siz yozgan ma'lumotga tayanadi."]),
    ("3", "Sinab ko'ring", ["Botni sinab ko'rish tugmasini bosing.", "Javobni faqat siz ko'rasiz."]),
    ("4", "Rejimni tanlang", ["Tasdiqlash: javobni siz yuborasiz.", "Avtomatik: bot ishonchli javoblarni o'zi yuboradi."]),
    ("5", "Savollar", ["Bot javob bera olmagan savollar menyuda, Savollar tugmasida.", "Javob yozing: mijozga yuboriladi."]),
    ("6", "Mini App", ["Hammasi bitta ilovada: xabarlar, mijozlar va bilim.", "Menyudagi Mini App tugmasi bilan oching."]),
    ("", "Boshlaymiz", ["Savollar bo'lsa: Qo'llanma → Nima qilmoqchisiz?", "Tayyormisiz? Hozir bilim kiriting."]),
]


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def gradient() -> Image.Image:
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        k = y / (H - 1)
        draw.line([(0, y), (W, y)], fill=tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * k) for i in range(3)))
    return img


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=fnt) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def scene_layer(index: int, t: float, fonts: dict) -> Image.Image:
    step, title, lines = SCENES[index]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    slide = int((1 - min(1.0, t / 0.6)) * 60)  # text slides up into place during the first 0.6 s
    if step:  # badge above the title, so the two never overlap
        draw.ellipse([W // 2 - 90, 520 + slide, W // 2 + 90, 700 + slide], fill=ACCENT)
        draw.text((W // 2, 610 + slide), step, font=fonts["step"], fill=(8, 12, 30), anchor="mm")
        y = 790 + slide
    else:
        y = 680 + slide
    draw.text((W // 2, y), title, font=fonts["title"], fill=WHITE, anchor="ma")
    y += 150
    for line in lines:
        for part in wrap(draw, line, fonts["body"], W - 160):
            draw.text((W // 2, y), part, font=fonts["body"], fill=MUTED, anchor="ma")
            y += 62
        y += 34
    return layer


def frame(index: int, t: float, bg: Image.Image, fonts: dict) -> bytes:
    alpha = min(1.0, t / FADE, (SCENE_SEC - t) / FADE)
    layer = scene_layer(index, t, fonts)
    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * max(0.0, alpha))))
    out = Image.alpha_composite(bg.convert("RGBA"), layer)
    # progress bar: the whole video, so the viewer knows how long it runs
    done = (index + t / SCENE_SEC) / len(SCENES)
    d = ImageDraw.Draw(out)
    d.rectangle([80, H - 110, W - 80, H - 98], fill=(40, 58, 110))
    d.rectangle([80, H - 110, 80 + int((W - 160) * done), H - 98], fill=ACCENT)
    return out.convert("RGB").tobytes()


def render(target: Path) -> None:
    fonts = {"title": font(FONT_BOLD, 96), "step": font(FONT_BOLD, 96), "body": font(FONT, 50)}
    bg = gradient()
    temp = target.with_name("." + target.stem + ".tmp.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "22",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for index in range(len(SCENES)):
            for n in range(int(SCENE_SEC * FPS)):
                proc.stdin.write(frame(index, n / FPS, bg, fonts))
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        temp.unlink(missing_ok=True)
        sys.exit("ffmpeg failed")
    os.replace(temp, target)  # only a finished file gets the real name


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "app" / "bot" / "media" / "intro.mp4"
    render(out)
    print(out, out.stat().st_size, "bytes")
