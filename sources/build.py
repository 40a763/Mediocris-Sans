"""Rebuild the Mediocris Sans, Mono and Headline variable font files.

Requirements: fonttools[woff] and ttfautohint 1.8.4 on PATH (or set TTFAUTOHINT).
Usage: python sources/build.py [--unhinted-only | --hinted-only | --headline-only]

Headline is always built unhinted. --headline-only does not require ttfautohint.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from fontTools.ttLib import TTFont
from hint import build_hinted
from headline.build import build as build_headline
from numeric_colon import install_numeric_colon
from styles import prepare_variable

ROOT = Path(__file__).resolve().parent.parent
FAMILIES = ("MediocrisSans", "MediocrisSansMono")


def build(family: str, tool: str | None, hinted_only: bool) -> None:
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
        # The source masters start at ExtraLight. Ship a real Regular default.
        font = TTFont(compiled)
        prepare_variable(font)
        compiled = Path(tmp) / 'regular-default.ttf'
        font.save(compiled)
        if tool:
            build_hinted(compiled, family, destination, tool)
        if not hinted_only:
            font = TTFont(compiled)
            install_numeric_colon(font)
            font.save(ttf)
            font.flavor = "woff2"
            font.save(destination / f"{family}-VF.woff2")
            # The original static cuts have independent spacing and outlines.
            static = destination / f"{family}-Regular.ttf"
            if static.exists():
                regular = TTFont(static, recalcTimestamp=False)
                install_numeric_colon(regular)
                regular.save(static)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--unhinted-only", action="store_true")
    mode.add_argument("--hinted-only", action="store_true")
    mode.add_argument("--headline-only", action="store_true")
    args = parser.parse_args()
    exe = None
    if not args.unhinted_only and not args.headline_only:
        exe = shutil.which(os.environ.get("TTFAUTOHINT", "ttfautohint"))
        if not exe:
            parser.error("Set TTFAUTOHINT to the executable path or pass --unhinted-only.")
    if not args.headline_only:
        for family in FAMILIES:
            build(family, exe, args.hinted_only)
    if not args.hinted_only:
        build_headline()
