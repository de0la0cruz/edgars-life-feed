#!/usr/bin/env python3
"""Sample one frame every 5 seconds and build a contact sheet.

Frames stay in scratch/ (gitignored). The sheet is for screening. Nothing
private is written into the catalog by this script.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_lib as lib

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_id")
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    if not args.source.exists():
        raise SystemExit(f"missing source {args.source}")
    frames = lib.SCRATCH / "frames" / args.asset_id
    frames.mkdir(parents=True, exist_ok=True)
    sheet = lib.SCRATCH / "sheets" / f"{args.asset_id}.jpg"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    draw = f"drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':fontsize=28:fontcolor=white:box=1:boxcolor=black@0.6:x=8:y=8"
    subprocess.run(
        [
            FFMPEG, "-y", "-i", str(args.source),
            "-vf", f"fps=1/5,scale=320:-2,{draw}",
            str(frames / "f%03d.jpg"),
        ],
        check=True,
    )
    count = len(list(frames.glob("f*.jpg")))
    if count == 0:
        raise SystemExit("no frames sampled")
    cols = 4 if count >= 4 else count
    subprocess.run(
        [
            FFMPEG, "-y", "-pattern_type", "glob", "-i", str(frames / "f*.jpg"),
            "-vf", f"tile={cols}x{max(1, (count + cols - 1) // cols)}",
            str(sheet),
        ],
        check=True,
    )
    print(f"frames {count} sheet {sheet}")


if __name__ == "__main__":
    main()
