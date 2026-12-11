#!/usr/bin/env python3
"""Checks for half-open intervals and deterministic allocation."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_lib as lib


def test_touch_is_not_overlap() -> None:
    assert lib.overlaps(0, 10, 5, 12)
    assert not lib.overlaps(0, 10, 10, 20)
    try:
        lib.overlaps(5, 5, 0, 1)
        raise AssertionError("zero-length interval should fail")
    except ValueError:
        pass


def test_allocate_sums_and_second_episode_avoids_used() -> None:
    sources = [
        {"asset_id": "a", "filename": "a.mov", "duration_s": 100, "screen_status": "CLEAN", "reason_code": "CLEAN", "kind": "camera"},
        {"asset_id": "b", "filename": "b.mov", "duration_s": 80, "screen_status": "CLEAN", "reason_code": "CLEAN", "kind": "camera"},
        {"asset_id": "c", "filename": "c.mov", "duration_s": 50, "screen_status": "CLEAN", "reason_code": "CLEAN", "kind": "camera"},
    ]
    first = lib.allocate(sources, 132.714, [], seed="ep2")
    total = round(sum(piece["end_s"] - piece["start_s"] for piece in first), 3)
    assert abs(total - 132.714) < 0.001, total
    assert len({piece["asset_id"] for piece in first}) >= 2
    for piece in first:
        assert piece["end_s"] - piece["start_s"] <= 90.001
    again = lib.allocate(sources, 132.714, [], seed="ep2")
    assert again == first
    second = lib.allocate(sources, 58.794, first, seed="ep4")
    for piece in second:
        assert lib.find_overlap(first, piece, piece["start_s"], piece["end_s"]) is None
    short = round(sum(piece["end_s"] - piece["start_s"] for piece in second), 3)
    assert abs(short - 58.794) < 0.001, short


def test_same_filename_different_asset_is_independent() -> None:
    left = {"asset_id": "1", "filename": "IMG_1.MOV", "start_s": 0, "end_s": 10}
    right = {"asset_id": "2", "filename": "IMG_1.MOV"}
    assert lib.find_overlap([left], right, 0, 10) is None


if __name__ == "__main__":
    test_touch_is_not_overlap()
    test_allocate_sums_and_second_episode_avoids_used()
    test_same_filename_different_asset_is_independent()
    print("ok")
