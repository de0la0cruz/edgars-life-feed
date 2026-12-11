#!/usr/bin/env python3
"""Shared paths and ledger rules for Edgar's Life in Video.

Intervals are half-open: [start_s, end_s). Two intervals overlap when each
starts before the other ends. Touching at an endpoint does not overlap.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATALOG = DATA / "video-source-catalog.jsonl"
LEDGER = DATA / "video-segment-ledger.jsonl"
COVERAGE = DATA / "video-coverage.json"
RENDERS = DATA / "video-renders.jsonl"
COSMOS_REFS = DATA / "video-cosmos-refs.jsonl"
AUDIO_DIR = ROOT / "audio"
VIDEO_DIR = ROOT / "video"
SCRATCH = ROOT / "scratch"
DETROIT = ZoneInfo("America/Detroit")

REASON_CODES = {
    "UNSCREENED",
    "SCREEN_UNSCREENED",
    "OTHER_PERSON",
    "CHILD",
    "EXCLUDED_PERSON",
    "NUDITY",
    "PRIVATE_SCREEN",
    "NOT_EDGAR",
    "UNCERTAIN",
    "CLEAN",
}
REJECT_REASONS = {"CHILD", "EXCLUDED_PERSON", "NUDITY", "PRIVATE_SCREEN", "NOT_EDGAR"}


def now_iso() -> str:
    return datetime.now(DETROIT).isoformat(timespec="seconds")


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path} line {n} is not JSON: {exc}") from exc
    return rows


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()


def latest_catalog(rows: list[dict] | None = None) -> list[dict]:
    """Last catalog line wins for each asset_id. Order follows first appearance."""
    if rows is None:
        rows = load_jsonl(CATALOG)
    order: list[str] = []
    by_id: dict[str, dict] = {}
    for row in rows:
        asset_id = row["asset_id"]
        if asset_id not in by_id:
            order.append(asset_id)
        by_id[asset_id] = row
    return [by_id[i] for i in order]


def same_source(a: dict, b: dict) -> bool:
    a_id = a.get("asset_id")
    b_id = b.get("asset_id")
    if a_id and b_id:
        return a_id == b_id
    return a.get("filename") == b.get("filename") and not a_id and not b_id


def overlaps(start_a: float, end_a: float, start_b: float, end_b: float) -> bool:
    if end_a <= start_a or end_b <= start_b:
        raise ValueError("interval end must be greater than start")
    return start_a < end_b and start_b < end_a


def subtract_spans(spans: list[tuple[float, float]], start: float, end: float) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for span_start, span_end in spans:
        if end <= span_start or start >= span_end:
            out.append((span_start, span_end))
            continue
        if start > span_start:
            out.append((span_start, start))
        if end < span_end:
            out.append((end, span_end))
    return [(a, b) for a, b in out if b - a > 0.0005]


def free_intervals(duration_s: float, used: list[tuple[float, float]]) -> list[tuple[float, float]]:
    spans = [(0.0, round(float(duration_s), 3))]
    for start, end in sorted(used):
        spans = subtract_spans(spans, start, end)
    return spans


def source_used(ledger: list[dict], source: dict) -> list[tuple[float, float]]:
    used = []
    for line in ledger:
        if same_source(line, source):
            used.append((float(line["start_s"]), float(line["end_s"])))
    return used


def find_overlap(existing: list[dict], source: dict, start: float, end: float) -> dict | None:
    for line in existing:
        if not same_source(line, source):
            continue
        if overlaps(start, end, float(line["start_s"]), float(line["end_s"])):
            return line
    return None


def assert_free(existing: list[dict], source: dict, start: float, end: float) -> None:
    hit = find_overlap(existing, source, start, end)
    if hit is not None:
        raise SystemExit(
            f"interval overlap on {source.get('asset_id') or source.get('filename')}: "
            f"[{start}, {end}) hits [{hit['start_s']}, {hit['end_s']})"
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audio_path(episode: int) -> Path:
    return AUDIO_DIR / f"edgars-life-vm{episode:03d}.m4a"


def video_path(episode: int) -> Path:
    return VIDEO_DIR / f"edgars-life-in-video-vm{episode:03d}.mp4"


def eligible_sources(catalog: list[dict], include_review: bool) -> list[dict]:
    chosen = []
    for row in catalog:
        status = row.get("screen_status")
        reason = row.get("reason_code")
        if status == "CLEAN" and reason == "CLEAN":
            chosen.append(row)
            continue
        if include_review and status == "REVIEW" and reason == "UNSCREENED" and row.get("kind") == "camera":
            if float(row["duration_s"]) >= 20:
                chosen.append(row)
    return chosen


def allocate(sources: list[dict], need_s: float, ledger: list[dict], seed: str,
             min_cut: float = 20.0, max_cut: float = 90.0) -> list[dict]:
    """Pick unused intervals that sum to need_s. Deterministic for a seed.

    Prefers 20-90s cuts and moves to another source after each cut. The last
    piece may be shorter than 20s so the sum matches the audio length.
    """
    if need_s <= 0:
        raise SystemExit("audio duration must be positive")
    pool = sorted(sources, key=lambda row: (row.get("asset_id") or "", row.get("filename") or ""))
    random.Random(seed).shuffle(pool)
    if not pool:
        raise SystemExit("no eligible source videos")

    need_ms = int(round(need_s * 1000))
    planned: list[dict] = []
    guard = 0
    while need_ms > 50:
        guard += 1
        if guard > 10000:
            raise SystemExit("allocation did not finish")
        progressed = False
        for source in pool:
            if need_ms <= 50:
                break
            used = source_used(ledger, source) + [
                (float(piece["start_s"]), float(piece["end_s"]))
                for piece in planned
                if same_source(piece, source)
            ]
            spans = free_intervals(float(source["duration_s"]), used)
            if need_ms < int(min_cut * 1000):
                take_ms = need_ms
                span = next(((a, b) for a, b in spans if int(round((b - a) * 1000)) >= take_ms), None)
                if span is None:
                    # Use a shorter remainder only when it exactly finishes the episode.
                    span = next((item for item in spans if int(round((item[1] - item[0]) * 1000)) > 50), None)
                    if span is None:
                        continue
                    take_ms = min(need_ms, int(round((span[1] - span[0]) * 1000)))
            else:
                target_ms = random.Random(f"{seed}:{guard}:{source.get('asset_id')}").randint(
                    int(min_cut * 1000), int(max_cut * 1000)
                )
                target_ms = min(target_ms, need_ms)
                span = next(((a, b) for a, b in spans if int(round((b - a) * 1000)) >= min(target_ms, int(min_cut * 1000))), None)
                if span is None:
                    continue
                span_ms = int(round((span[1] - span[0]) * 1000))
                take_ms = min(span_ms, target_ms)
                if take_ms < int(min_cut * 1000):
                    continue
            start_ms = int(round(span[0] * 1000))
            end_ms = start_ms + take_ms
            start_s = start_ms / 1000
            end_s = end_ms / 1000
            assert_free(ledger + planned, source, start_s, end_s)
            planned.append({
                "asset_id": source.get("asset_id"),
                "filename": source.get("filename"),
                "start_s": start_s,
                "end_s": end_s,
            })
            need_ms -= take_ms
            progressed = True
        if not progressed:
            raise SystemExit(
                f"not enough unused footage: short by {need_ms / 1000:.3f}s"
            )
    return planned


def write_coverage(catalog: list[dict], ledger: list[dict]) -> None:
    sources = []
    for row in catalog:
        duration = float(row["duration_s"])
        used = 0.0
        for line in ledger:
            if same_source(line, row):
                used += float(line["end_s"]) - float(line["start_s"])
        used = round(used, 3)
        remaining = round(max(0.0, duration - used), 3)
        percent = round((used / duration) * 100, 2) if duration else 0
        sources.append({
            "asset_id": row["asset_id"],
            "filename": row["filename"],
            "seconds_total": round(duration, 3),
            "seconds_used": used,
            "seconds_remaining": remaining,
            "percent_used": percent,
            "screen_status": row["screen_status"],
        })
    payload = {"generated_at": now_iso(), "source_count": len(sources), "sources": sources}
    COVERAGE.parent.mkdir(parents=True, exist_ok=True)
    COVERAGE.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
