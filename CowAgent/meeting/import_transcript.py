"""Import a transcript JSON/JSONL file into the local meeting store.

Accepts:
  - {"segments": [...]} or {"lines": [...]}
  - a JSON list of segments
  - JSONL, one segment object per line

Each segment needs text, optional speaker, and optional start/end (seconds or
"HH:MM:SS.mmm"). The result is written to ~/cow/meetings/<id>.json.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def parse_time(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", ".")
    # tolerate "0:00:13.95" and "00:13.95"
    parts = [p for p in re.split(r"[:：]", s) if p != ""]
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(s.rstrip("sS"))
    except Exception:
        return None


def load_segments(path: Path):
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("segments"), list):
            return data["segments"]
        if isinstance(data.get("lines"), list):
            return data["lines"]
        # One WebSocket/result envelope with nested output
        for value in data.values():
            if isinstance(value, dict):
                nested = value.get("segments") or value.get("lines")
                if isinstance(nested, list):
                    return nested
    raise ValueError("could not find a segment list in the input")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--title", default="")
    p.add_argument("--date", default="")
    p.add_argument("--source", default="import")
    p.add_argument("--participant", action="append", default=[], help="speaker=name[:role]")
    p.add_argument("--out-dir", default=str(Path.home() / "cow" / "meetings"))
    args = p.parse_args()

    segments = []
    for seg in load_segments(Path(args.input)):
        if not isinstance(seg, dict):
            continue
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        segments.append(
            {
                "speaker": str(seg.get("speaker") or ""),
                "start": parse_time(seg.get("start")),
                "end": parse_time(seg.get("end")),
                "text": text,
            }
        )

    participants = []
    for item in args.participant:
        speaker, _, rest = item.partition("=")
        name, _, role = rest.partition(":")
        participants.append({"speaker": speaker.strip(), "name": name.strip(), "role": role.strip()})

    meeting = {
        "id": args.id,
        "title": args.title or args.id,
        "date": args.date,
        "source": args.source,
        "participants": participants,
        "segments": segments,
    }
    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{args.id}.json"
    out.write_text(json.dumps(meeting, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"imported {len(segments)} segments -> {out}")


if __name__ == "__main__":
    main()
