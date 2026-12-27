"""Check hinted baseline alignment at small sizes. Requires freetype-py."""

from itertools import product
from pathlib import Path
import sys

import freetype as ft
from fontTools.ttLib import TTFont


def verify(path):
    font = TTFont(path)
    face = ft.Face(str(path))
    tags = [a.axisTag for a in font["fvar"].axes]
    variants = [
        n
        for n in ("nine", "nine.ss13", "nine.tf", "nine.tf.ss13")
        if n in font.getGlyphOrder()
    ]
    flags = ft.FT_LOAD_NO_AUTOHINT | ft.FT_LOAD_PEDANTIC | ft.FT_LOAD_NO_BITMAP

    def baseline(n):
        face.load_glyph(font.getGlyphID(n), flags)
        return min(y for _, y in face.glyph.outline.points)

    count = 0
    for weight, width, ital, opsz in product(
        range(200, 901, 100),
        [75, 87.5, 100, 112.5, 125],
        [0, 1] if "ital" in tags else [0],
        [0, 11, 12, 100] if "opsz" in tags else [0],
    ):
        loc = dict(wght=weight, wdth=width, ital=ital, opsz=opsz)
        face.set_var_design_coords([loc[tag] for tag in tags])
        for size in range(8, 41):
            face.set_pixel_sizes(0, size)
            for n in variants:
                six = n.replace("nine", "six")
                eight = "eight.tf" if ".tf" in n else "eight"
                ys = [baseline(k) for k in (six, eight, n)]
                if max(ys) - min(ys) >= 32 or abs(ys[-1]) >= 32:
                    raise AssertionError((path, n, loc, size, ys))
                count += 1
    print(path.name, count, "baseline checks passed")


if __name__ == "__main__":
    root = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent.parent / "fonts"
    )
    for family in ["MediocrisSans", "MediocrisSansMono"]:
        verify(root / family / (family + "-Hinted-VF.ttf"))
