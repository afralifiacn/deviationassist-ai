"""Potong sprite sheet jadi cursor PNG transparan + cursors.json (hotspot).

Jalankan dari root project:  python tools/make_cursors.py
Butuh Pillow (hanya untuk script ini):  pip install pillow
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "cursors" / "source"
OUT = ROOT / "assets" / "cursors"
SIZE = 48  # 32 = paling aman, 48 = lebih jelas, maks 128
COLS, ROWS = 4, 3

SHEETS = {
    "S": "Cute_Sci-Fi_Cursor_Icon_Set-1.png",
    "L": "Kawaii_Lab_Robot_Cursor_Pack-2.png",
}

# nama: (sheet, baris, kolom, hotspot_x, hotspot_y)
# hotspot = pecahan (0-1) dari gambar yang sudah di-crop. Perkiraan, boleh di-tuning.
CURSORS = {
    "default":     ("S", 0, 0, 0.03, 0.18),
    "active":      ("S", 0, 2, 0.30, 0.18),
    "wait":        ("S", 0, 3, 0.02, 0.22),
    "text":        ("S", 1, 0, 0.68, 0.65),
    "crosshair":   ("S", 1, 1, 0.50, 0.61),
    "move":        ("S", 1, 2, 0.51, 0.61),
    "pointer":     ("S", 1, 3, 0.50, 0.25),
    "nwse":        ("S", 2, 0, 0.40, 0.66),
    "ew":          ("S", 2, 1, 0.46, 0.67),
    "ns":          ("S", 2, 2, 0.32, 0.60),
    "not-allowed": ("S", 2, 3, 0.48, 0.64),
    "progress":    ("L", 1, 0, 0.35, 0.60),
    "help":        ("L", 1, 2, 0.40, 0.60),
}


def cut(sheet: Image.Image, row: int, col: int) -> Image.Image:
    w, h = sheet.size
    cw, ch = w // COLS, h // ROWS
    cell = sheet.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch)).convert("RGBA")
    if cell.getpixel((0, 0))[3] == 255:  # background opak (putih) -> buang
        ImageDraw.floodfill(cell, (0, 0), (255, 255, 255, 0), thresh=40)
    # buang sisa piksel hampir transparan supaya bbox rapat
    alpha = cell.getchannel("A").point(lambda a: 0 if a < 12 else a)
    cell.putalpha(alpha)
    return cell.crop(cell.getbbox())


def main() -> None:
    sheets = {k: Image.open(SRC / v) for k, v in SHEETS.items()}
    meta = {}
    for name, (sh, r, c, fx, fy) in CURSORS.items():
        img = cut(sheets[sh], r, c)
        scale = (SIZE - 2) / max(img.size)
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale))),
            Image.LANCZOS,
        )
        canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        ox, oy = (SIZE - img.width) // 2, (SIZE - img.height) // 2
        canvas.paste(img, (ox, oy), img)
        canvas.save(OUT / f"{name}.png")
        meta[name] = [round(ox + fx * img.width), round(oy + fy * img.height)]
        print(name, meta[name])
    (OUT / "cursors.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
