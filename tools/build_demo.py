"""Builds a single self-contained demo HTML (font and anime.js embedded).

python tools/build_demo.py [output.html]   (default: dist/WinDrop-Demo.html)
"""
import base64
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build(out):
    with open(os.path.join(ROOT, "demo", "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    with open(os.path.join(ROOT, "vendor", "anime.min.js"), encoding="utf-8") as fh:
        anime = fh.read()
    with open(os.path.join(ROOT, "vendor", "geist.woff2"), "rb") as fh:
        font = base64.b64encode(fh.read()).decode()
    for needle in ('url(../vendor/geist.woff2)', '<script src="../vendor/anime.min.js"></script>'):
        if needle not in html:
            raise SystemExit(f"demo/index.html no longer contains {needle!r}")
    html = html.replace('url(../vendor/geist.woff2)', f'url(data:font/woff2;base64,{font})')
    html = html.replace('<script src="../vendor/anime.min.js"></script>', f"<script>{anime}</script>")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist", "WinDrop-Demo.html")))
