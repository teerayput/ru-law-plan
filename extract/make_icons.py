"""Generate PWA icons into icons/ (navy background, gold "น.บ." and "ม.ร.")."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "icons"
OUT.mkdir(exist_ok=True)
FONTS = [r"C:\Windows\Fonts\LeelaUIb.ttf", r"C:\Windows\Fonts\leelawdb.ttf",
         r"C:\Windows\Fonts\tahomabd.ttf"]
FONT = next(f for f in FONTS if Path(f).exists())
NAVY, GOLD, WHITE = (30, 58, 138), (250, 204, 21), (255, 255, 255)


def icon(size, maskable=False, rounded=True):
    s = 4  # supersample
    big = size * s
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable or not rounded:
        d.rectangle([0, 0, big, big], fill=NAVY)
    else:
        d.rounded_rectangle([0, 0, big - 1, big - 1], radius=big * 0.22, fill=NAVY)
    scale = 0.78 if maskable else 1.0  # keep content inside the maskable safe zone
    cx = big / 2

    def text(t, frac, y, color):
        f = ImageFont.truetype(FONT, int(big * frac * scale))
        w = d.textlength(t, font=f)
        d.text((cx - w / 2, big / 2 + (y * big * scale)), t, font=f, fill=color, anchor="ls")

    text("น.บ.", 0.36, 0.10, GOLD)
    d.rectangle([cx - big * 0.26 * scale, big / 2 + big * 0.17 * scale,
                 cx + big * 0.26 * scale, big / 2 + big * 0.19 * scale], fill=WHITE)
    text("ม.ร.", 0.16, 0.36, WHITE)
    return img.resize((size, size), Image.LANCZOS)


icon(192).save(OUT / "icon-192.png")
icon(512).save(OUT / "icon-512.png")
icon(512, maskable=True).save(OUT / "icon-maskable-512.png")
icon(180, rounded=False).convert("RGB").save(OUT / "apple-touch-icon.png")  # iOS rounds it itself
icon(64).save(OUT / "favicon-64.png")
print("font:", FONT)
print("wrote", sorted(p.name for p in OUT.iterdir()))
