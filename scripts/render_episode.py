#!/usr/bin/env python3
"""Cut one Edgar's Life in Video episode from unused Photos intervals.

The picture is muted footage. The final file muxes the original voice-memo
audio. Ledger lines are appended only after ffprobe confirms the duration.
A second run for the same episode does not allocate new intervals.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_lib as lib

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def source_file(source: dict) -> Path | None:
    folder = lib.SCRATCH / "originals" / source["asset_id"]
    if not folder.exists():
        return None
    videos = [
        path for path in folder.iterdir()
        if path.suffix.lower() in {".mov", ".mp4", ".m4v"} and path.is_file()
    ]
    if not videos:
        return None
    return sorted(videos)[0]


def scale_filter(start: float, end: float) -> str:
    scale = "scale='if(gte(iw,ih),1920,-2)':'if(gte(iw,ih),-2,1920)':flags=lanczos"
    return f"trim=start={start}:end={end},setpts=PTS-STARTPTS,{scale},fps=30,format=yuv420p"


def encode_segment(source: Path, dest: Path, start: float, end: float) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-y", "-i", str(source), "-an",
            "-vf", scale_filter(start, end),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(dest),
        ],
        check=True,
    )


def concat_and_mux(segments: list[Path], audio: Path, dest: Path, duration: float) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    listing = dest.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{path}'\n" for path in segments), encoding="utf-8")
    silent = dest.with_suffix(".silent.mp4")
    subprocess.run(
        [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", "-an", str(silent)],
        check=True,
    )
    subprocess.run(
        [
            FFMPEG, "-y", "-i", str(silent), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-t", f"{duration:.3f}",
            str(dest),
        ],
        check=True,
    )


def episode_lines(ledger: list[dict], episode: int) -> list[dict]:
    return [line for line in ledger if int(line["episode"]) == episode]


def plan(episode: int, include_review: bool) -> tuple[float, list[dict]]:
    if episode == 1:
        raise SystemExit("memo 1 is excluded")
    audio = lib.audio_path(episode)
    if not audio.exists():
        raise SystemExit(f"missing audio {audio}")
    duration = probe_duration(audio)
    catalog = lib.eligible_sources(lib.latest_catalog(), include_review=include_review)
    pieces = lib.allocate(
        catalog,
        duration,
        lib.load_jsonl(lib.LEDGER),
        seed=f"edgars-life-in-video:{episode}",
    )
    return duration, pieces


def render(episode: int) -> None:
    ledger = lib.load_jsonl(lib.LEDGER)
    already = episode_lines(ledger, episode)
    dest = lib.video_path(episode)
    if already:
        if dest.exists():
            print(f"episode {episode} already rendered ({len(already)} intervals)")
            return
        raise SystemExit(
            f"episode {episode} is in the ledger but {dest.name} is missing; not allocating new intervals"
        )
    duration, pieces = plan(episode, include_review=False)
    segment_paths = []
    work = lib.SCRATCH / f"ep{episode:03d}"
    for index, piece in enumerate(pieces, 1):
        folder = lib.SCRATCH / "originals" / piece["asset_id"]
        local = source_file(piece)
        if local is None:
            raise SystemExit(f"source not local yet: {piece['asset_id']} (export into {folder})")
        dest_seg = work / f"seg{index:02d}.mp4"
        encode_segment(local, dest_seg, float(piece["start_s"]), float(piece["end_s"]))
        piece["sha"] = lib.sha256_file(dest_seg)
        piece["segment"] = str(dest_seg.relative_to(lib.ROOT))
        segment_paths.append(dest_seg)
    concat_and_mux(segment_paths, lib.audio_path(episode), dest, duration)
    got = probe_duration(dest)
    if abs(got - duration) > 0.1:
        raise SystemExit(f"duration {got:.3f}s is outside 0.1s of audio {duration:.3f}s; ledger not written")
    created = lib.now_iso()
    for piece in pieces:
        lib.append_jsonl(lib.LEDGER, {
            "asset_id": piece["asset_id"],
            "created_at": created,
            "end_s": piece["end_s"],
            "episode": episode,
            "filename": piece["filename"],
            "sha": piece["sha"],
            "start_s": piece["start_s"],
        })
    lib.append_jsonl(lib.RENDERS, {
        "audio_duration_s": round(duration, 3),
        "bytes": dest.stat().st_size,
        "created_at": created,
        "duration_s": round(got, 3),
        "episode": episode,
        "file": str(dest.relative_to(lib.ROOT)),
        "intervals": len(pieces),
        "sha256": lib.sha256_file(dest),
    })
    lib.write_coverage(lib.latest_catalog(), lib.load_jsonl(lib.LEDGER))
    print(f"rendered episode {episode}: {got:.3f}s from {len(pieces)} intervals -> {dest}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--include-review", action="store_true",
                        help="dry-run only: plan from unscreened camera videos")
    args = parser.parse_args()
    if args.include_review and not args.dry_run:
        raise SystemExit("--include-review is only valid with --dry-run")
    if args.dry_run:
        duration, pieces = plan(args.episode, include_review=args.include_review)
        total = round(sum(piece["end_s"] - piece["start_s"] for piece in pieces), 3)
        print(json.dumps({
            "episode": args.episode,
            "audio_duration_s": round(duration, 3),
            "planned_s": total,
            "intervals": pieces,
        }, indent=2))
        return
    render(args.episode)


if __name__ == "__main__":
    main()
