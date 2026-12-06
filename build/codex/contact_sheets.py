"""Arranges the Blender preview sheets at a readable scale for review."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


ROOT = Path(__file__).resolve().parents[2] / "build" / "blender"
WEAPONS = ("fa9", "k21", "pm45", "cal12", "v762", "p9", "m44")


def arrange(kind, batch, page, columns, width, height, suffix):
    rows = (len(batch) + columns - 1) // columns
    header = 23
    sheet = Image.new("RGB", (columns * width, rows * (height + header)), "#171b20")
    draw = ImageDraw.Draw(sheet)
    for i, weapon in enumerate(batch):
        x, y = (i % columns) * width, (i // columns) * (height + header)
        draw.text((x + 12, y + 6), weapon.upper(), fill="white")
        with Image.open(ROOT / f"{kind}_{weapon}.png") as source:
            tile = ImageOps.contain(source.convert("RGB"), (width, height))
        sheet.paste(tile, (x + (width - tile.width) // 2, y + header))
    sheet.save(ROOT / f"codex_{kind}_{suffix}_{page}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("gun", "fp"))
    parser.add_argument("--suffix", default="after")
    args = parser.parse_args()
    kind = args.kind
    batches = (WEAPONS[:4], WEAPONS[4:])
    for page, batch in enumerate(batches, 1):
        if kind == "gun":
            arrange(kind, batch, page, len(batch), 440, 824, args.suffix)
        else:
            arrange(kind, batch, page, 2, 900, 380, args.suffix)
