"""Regenerates assets/icon.png and assets/icon.ico with Pillow: python tools/make_icon.py"""
import os

from PIL import Image, ImageDraw

S = 1024
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def make():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (S, S))
    top, bottom = (37, 99, 235), (124, 58, 237)
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=220, fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    # drop shape
    cx, cy, r = S // 2, 600, 230
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=white)
    d.polygon([(cx - 200, cy - 115), (cx, 150), (cx + 200, cy - 115)], fill=white)
    # down arrow inside the drop
    blue = (79, 70, 229, 255)
    d.rectangle([cx - 45, 440, cx + 45, 620], fill=blue)
    d.polygon([(cx - 130, 600), (cx + 130, 600), (cx, 750)], fill=blue)

    os.makedirs(OUT, exist_ok=True)
    img.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "icon.png"))
    img.save(os.path.join(OUT, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


if __name__ == "__main__":
    make()
