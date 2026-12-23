"""Local HTTP ingestion API for meeting transcripts.

The recording/transcription layer can POST a meeting package to
http://127.0.0.1:8765/ingest. It is deliberately a small standard-library
server so it has no framework dependency and can run beside CowAgent.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

DATA_DIR = Path(
    os.environ.get("MEETING_DATA_DIR")
    or (Path.home() / "cow" / "meetings")
).expanduser()
PORT = int(os.environ.get("MEETING_INGEST_PORT", "8765"))
TOKEN = os.environ.get("MEETING_INGEST_TOKEN", "")


def _parse_time(value: Any):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", ".")
    parts = [p for p in re.split(r"[:：]", s) if p != ""]
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(s.rstrip("sS"))
    except Exception:
        return None


def _extract_segments(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        raw = payload
    elif isinstance(payload, dict):
        raw = None
        for key in ("segments", "lines", "transcript"):
            if isinstance(payload.get(key), list):
                raw = payload[key]
                break
        if raw is None and isinstance(payload.get("meeting"), dict):
            meeting = payload["meeting"]
            for key in ("segments", "lines"):
                if isinstance(meeting.get(key), list):
                    raw = meeting[key]
                    break
        if raw is None:
            raw = []
    else:
        raw = []

    segments = []
    for seg in raw:
        if not isinstance(seg, dict):
            continue
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        speaker = seg.get("speaker")
        segments.append(
            {
                "speaker": "" if speaker is None else str(speaker),
                "start": _parse_time(seg.get("start")),
                "end": _parse_time(seg.get("end")),
                "text": text,
            }
        )
    return segments


def _clean_id(value: str) -> str:
    cleaned = "".join(c for c in (value or "") if c.isalnum() or c in "-_")
    return cleaned or f"meeting-{datetime.now().strftime('%Y%m%d-%H%M%S')}"


def _meeting_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    meeting_meta = payload.get("meeting") if isinstance(payload.get("meeting"), dict) else {}
    meeting_id = _clean_id(
        str(payload.get("id") or payload.get("meeting_id") or meeting_meta.get("id") or "")
    )
    title = str(
        payload.get("title")
        or meeting_meta.get("title")
        or payload.get("name")
        or meeting_id
    ).strip()
    date = str(
        payload.get("date")
        or meeting_meta.get("date")
        or datetime.now().strftime("%Y-%m-%d")
    ).strip()
    participants = payload.get("participants") or meeting_meta.get("participants") or []
    participants = participants if isinstance(participants, list) else []
    segments = _extract_segments(payload)
    return {
        "id": meeting_id,
        "title": title,
        "date": date,
        "source": str(payload.get("source") or "ingest"),
        "participants": participants,
        "segments": segments,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "CowMeetingIngest/1.0"

    def _send(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        if not TOKEN:
            return True
        expected = f"Bearer {TOKEN}"
        return self.headers.get("Authorization", "") == expected

    def do_GET(self):
        if self.path.rstrip("/") in ("", "/health"):
            self._send(200, {"status": "ok", "service": "meeting-ingest", "data_dir": str(DATA_DIR)})
            return
        self._send(404, {"status": "error", "message": "not found"})

    def do_POST(self):
        if self.path.split("?", 1)[0].rstrip("/") != "/ingest":
            self._send(404, {"status": "error", "message": "not found"})
            return
        if not self._authorized():
            self._send(401, {"status": "error", "message": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("payload must be an object")
        except Exception as exc:
            self._send(400, {"status": "error", "message": f"invalid JSON: {exc}"})
            return

        try:
            meeting = _meeting_from_payload(payload)
            if not meeting["segments"]:
                raise ValueError("no transcript segments found")
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            path = DATA_DIR / f"{meeting['id']}.json"
            path.write_text(json.dumps(meeting, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send(
                200,
                {
                    "status": "success",
                    "meeting_id": meeting["id"],
                    "segments": len(meeting["segments"]),
                    "path": str(path),
                },
            )
        except Exception as exc:
            self._send(400, {"status": "error", "message": str(exc)})

    def log_message(self, fmt, *args):
        print(f"[meeting-ingest] {self.address_string()} {fmt % args}", flush=True)


def main():
    print(
        f"[meeting-ingest] listening on http://127.0.0.1:{PORT} data={DATA_DIR}",
        flush=True,
    )
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
