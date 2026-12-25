"""Rebuild the Linea Sans variable font files from the TTX source.

Requirements: fonttools[woff] (see requirements.txt).
Usage: python sources/build.py
"""

from pathlib import Path
import subprocess
import sys
import tempfile

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FAMILIES = ("LineaSans", "LineaSansMono")


def build(family: str) -> None:
    source = ROOT / "sources" / f"{family}-VF.ttx"
    destination = ROOT / "fonts" / family
    destination.mkdir(parents=True, exist_ok=True)
    ttf = destination / f"{family}-VF.ttf"
    with tempfile.TemporaryDirectory() as tmp:
        compiled = Path(tmp) / ttf.name
        subprocess.run(
            [sys.executable, "-m", "fontTools.ttx", "-q", "-o", str(compiled), str(source)],
            check=True,
        )
        font = TTFont(compiled)
        font.save(ttf)
        font.flavor = "woff2"
        font.save(destination / f"{family}-VF.woff2")


if __name__ == "__main__":
    for family in FAMILIES:
        build(family)
