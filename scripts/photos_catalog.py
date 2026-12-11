#!/usr/bin/env python3
"""Append a Photos metadata catalog of videos that include Edgar.

Reads Photos.sqlite in read-only mode. Does not copy the library and does not
download originals. Screening status starts at REVIEW, except assets that
already show a child or an excluded person, which are REJECT. Names from the
private exclusion list are read at runtime and are never written.
"""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_lib as lib

PHOTOS_DB = Path.home() / "Pictures/Photos Library.photoslibrary/database/Photos.sqlite"
EXCLUSION_HANDOFF = (
    Path.home()
    / "Desktop/Edgar's AI Applications/edgars-life-in-video/HANDOFF-life-in-video-2026-12-11.md"
)
COCOA_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)


def parse_exclusion_line(text: str) -> tuple[str, list[str]]:
    for raw in text.splitlines():
        line = raw.strip().lstrip("-").strip()
        if "any child" not in line or "Exclude " not in line:
            continue
        left, right = line.split("Exclude ", 1)
        if not left.startswith("No "):
            continue
        child = left[len("No ") :].split(" or any child", 1)[0].strip()
        parts: list[str] = []
        for chunk in right.strip().rstrip(".").split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if " and " in chunk:
                parts.extend(bit.strip() for bit in chunk.split(" and ") if bit.strip())
            else:
                parts.append(chunk)
        if child and len(parts) >= 4:
            return child, parts
    raise SystemExit("private exclusion line was not found or was incomplete")


def name_hit(full: str, display: str, needle: str) -> bool:
    blob = f"{full} {display}".lower()
    return needle.lower() in blob


def is_screen(filename: str) -> bool:
    folded = filename.lower().replace(" ", "")
    return folded.startswith("screenrecording") or folded.startswith("rpreplay")


def cocoa_to_iso(value: float | None) -> str | None:
    if value is None:
        return None
    moment = COCOA_EPOCH + timedelta(seconds=float(value))
    return moment.astimezone(lib.DETROIT).isoformat(timespec="seconds")


def classify(persons: list[dict], child_name: str, excluded: list[str]) -> tuple[str, str]:
    child = False
    excluded_hit = False
    other = False
    for person in persons:
        full = person.get("full") or ""
        display = person.get("display") or ""
        age = person.get("age")
        if person.get("untagged") or person.get("pk") is None:
            other = True
            continue
        if age in (1, 2) or name_hit(full, display, child_name):
            child = True
            continue
        if any(name_hit(full, display, name) for name in excluded):
            excluded_hit = True
            continue
        other = True
    if child:
        return "REJECT", "CHILD"
    if excluded_hit:
        return "REJECT", "EXCLUDED_PERSON"
    if other:
        return "REVIEW", "OTHER_PERSON"
    return "REVIEW", "UNSCREENED"


def main() -> None:
    child_name, excluded = parse_exclusion_line(EXCLUSION_HANDOFF.read_text(encoding="utf-8"))
    if len(excluded) < 4 or not child_name:
        raise SystemExit("exclusion list failed to load")

    uri = f"file:{PHOTOS_DB}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    me_rows = conn.execute(
        "SELECT Z_PK, ZISMECONFIDENCE FROM ZPERSON WHERE ZISMECONFIDENCE >= 0.99"
    ).fetchall()
    if len(me_rows) != 1:
        raise SystemExit(f"expected one owner person, found {len(me_rows)}")
    me_pk = int(me_rows[0]["Z_PK"])

    people = {}
    for row in conn.execute(
        "SELECT Z_PK, IFNULL(ZFULLNAME,''), IFNULL(ZDISPLAYNAME,''), ZAGETYPE FROM ZPERSON"
    ):
        people[int(row[0])] = {"pk": int(row[0]), "full": row[1], "display": row[2], "age": row[3]}

    assets = conn.execute(
        """
        SELECT a.Z_PK, a.ZUUID, a.ZFILENAME, a.ZDIRECTORY, a.ZDURATION, a.ZWIDTH, a.ZHEIGHT,
               a.ZDATECREATED, IFNULL(x.ZORIGINALFILENAME, '')
        FROM ZASSET a
        LEFT JOIN ZADDITIONALASSETATTRIBUTES x ON x.ZASSET = a.Z_PK
        WHERE a.ZKIND = 1
          AND IFNULL(a.ZTRASHEDSTATE, 0) = 0
          AND IFNULL(a.ZHIDDEN, 0) = 0
          AND a.Z_PK IN (SELECT ZASSETFORFACE FROM ZDETECTEDFACE WHERE ZPERSONFORFACE = ?)
        """,
        (me_pk,),
    ).fetchall()

    by_pk: dict[int, dict] = {}
    for row in assets:
        pk = int(row["Z_PK"])
        original = row[8] or row["ZFILENAME"]
        by_pk[pk] = {
            "pk": pk,
            "asset_id": row["ZUUID"],
            "filename": original,
            "library_filename": row["ZFILENAME"],
            "library_directory": row["ZDIRECTORY"],
            "duration_s": round(float(row["ZDURATION"] or 0), 3),
            "width": row["ZWIDTH"],
            "height": row["ZHEIGHT"],
            "date_created": cocoa_to_iso(row["ZDATECREATED"]),
        }

    faces: dict[int, list[dict]] = {pk: [] for pk in by_pk}
    placeholders = ",".join("?" for _ in by_pk)
    for row in conn.execute(
        f"SELECT ZASSETFORFACE, ZPERSONFORFACE FROM ZDETECTEDFACE WHERE ZASSETFORFACE IN ({placeholders})",
        tuple(by_pk),
    ):
        asset_pk = int(row[0])
        person_pk = row[1]
        if person_pk is None:
            faces[asset_pk].append({"untagged": True, "pk": None})
            continue
        person_pk = int(person_pk)
        if person_pk == me_pk:
            continue
        person = people.get(person_pk, {"pk": person_pk, "full": "", "display": "", "age": None})
        faces[asset_pk].append(person)

    existing_ids = {row["asset_id"] for row in lib.load_jsonl(lib.CATALOG)}
    stamped = lib.now_iso()
    added = 0
    counts = {"CLEAN": 0, "REVIEW": 0, "REJECT": 0}
    reasons: dict[str, int] = {}
    for pk, asset in sorted(by_pk.items(), key=lambda item: item[1]["asset_id"]):
        if asset["asset_id"] in existing_ids:
            continue
        others = []
        seen = set()
        for person in faces[pk]:
            key = person.get("pk")
            marker = ("untagged",) if person.get("untagged") else ("pk", key)
            if marker in seen:
                continue
            seen.add(marker)
            others.append(person)
        status, reason = classify(others, child_name, excluded)
        if is_screen(asset["filename"]) and status == "REVIEW" and reason == "UNSCREENED":
            reason = "SCREEN_UNSCREENED"
        if reason not in lib.REASON_CODES or status not in {"REVIEW", "REJECT", "CLEAN"}:
            raise SystemExit(f"bad classification {status} {reason}")
        line = {
            "asset_id": asset["asset_id"],
            "catalogued_at": stamped,
            "date_created": asset["date_created"],
            "duration_s": asset["duration_s"],
            "filename": asset["filename"],
            "frames_sampled": 0,
            "height": asset["height"],
            "kind": "screen-recording" if is_screen(asset["filename"]) else "camera",
            "library_directory": asset["library_directory"],
            "library_filename": asset["library_filename"],
            "other_person_count": len(others),
            "reason_code": reason,
            "screen_status": status,
            "screened_at": None,
            "width": asset["width"],
        }
        blob = json_blob(line)
        forbidden = [child_name, *excluded]
        if any(name.lower() in blob.lower() for name in forbidden if name):
            raise SystemExit("catalog line would have contained a private name; not written")
        lib.append_jsonl(lib.CATALOG, line)
        added += 1
        counts[status] = counts.get(status, 0) + 1
        reasons[reason] = reasons.get(reason, 0) + 1

    catalog = lib.latest_catalog()
    lib.write_coverage(catalog, lib.load_jsonl(lib.LEDGER))
    print(f"added {added} catalog lines; latest sources {len(catalog)}")
    print("status", counts)
    print("reasons", dict(sorted(reasons.items())))
    seconds = round(sum(float(row["duration_s"]) for row in catalog), 1)
    print(f"duration_s {seconds}")


def json_blob(line: dict) -> str:
    import json
    return json.dumps(line)


if __name__ == "__main__":
    main()
