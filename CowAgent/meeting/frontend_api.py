"""Small REST API for a frontend.

Endpoints are intentionally plain JSON over HTTP on 127.0.0.1:8770. The meeting
data functions live in meeting/server.py; this layer only serializes them and
adds the capture process controls the UI needs.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import uuid

import requests
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

os.environ.setdefault("MEETING_DATA_DIR", str(Path.home() / "cow" / "meetings"))
os.environ.setdefault("MEETING_LLM_API_BASE", "https://api.deepseek.com/v1")
os.environ.setdefault("MEETING_LLM_MODEL", "deepseek-flash")

import server as meeting  # noqa: E402

PORT = int(os.environ.get("MEETING_API_PORT", "8770"))
CAPTURE_SCRIPT = HERE / "capture_client.py"
FRONTEND_DIST = HERE.parent / "meeting_frontend" / "dist"
WLK_TRANSCRIBE_URL = os.environ.get(
    "WLK_TRANSCRIBE_URL", "http://127.0.0.1:8000/v1/audio/transcriptions"
)
MEETING_INGEST_URL = os.environ.get("MEETING_INGEST_URL", "http://127.0.0.1:8765/ingest")
MAX_UPLOAD_BYTES = 512 * 1024 * 1024
CHAT_SESSIONS_PATH = Path(
    os.environ.get("CHAT_SESSIONS_PATH", str(Path.home() / "cow" / "chat_sessions.json"))
).expanduser()
CHAT_LOCK = threading.RLock()
CAPTURE_LOCK = threading.RLock()
CAPTURE_PROC = None
CAPTURE_EVENTS: list = []


def _json_response(handler, status, data):
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.end_headers()
    handler.wfile.write(raw)


def _read_json(handler):
    length = int(handler.headers.get("Content-Length") or "0")
    raw = handler.rfile.read(length) if length else b"{}"
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"invalid JSON: {exc}")
    if not isinstance(data, dict):
        raise ValueError("body must be a JSON object")
    return data


def _as_obj(text):
    try:
        return json.loads(text)
    except Exception:
        return {"raw": text}


def _capture_reader(proc):
    try:
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except Exception:
                event = {"event": "log", "message": line}
            with CAPTURE_LOCK:
                CAPTURE_EVENTS.append(event)
                if len(CAPTURE_EVENTS) > 200:
                    del CAPTURE_EVENTS[:-200]
    except Exception:
        pass


def _capture_status():
    with CAPTURE_LOCK:
        proc = CAPTURE_PROC
        running = proc is not None and proc.poll() is None
        return {
            "running": running,
            "pid": proc.pid if proc is not None else None,
            "returncode": proc.poll() if proc is not None else None,
            "events": list(CAPTURE_EVENTS[-80:]),
        }


def _start_capture(body):
    global CAPTURE_PROC, CAPTURE_EVENTS
    with CAPTURE_LOCK:
        if CAPTURE_PROC is not None and CAPTURE_PROC.poll() is None:
            return 409, {"status": "error", "message": "capture already running", "capture": _capture_status()}

        meeting_id = str(body.get("meeting_id") or f"capture-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        title = str(body.get("title") or "腾讯会议")
        date = str(body.get("date") or datetime.now().strftime("%Y-%m-%d"))
        cmd = [
            sys.executable,
            str(CAPTURE_SCRIPT),
            "--meeting-id", meeting_id,
            "--title", title,
            "--date", date,
        ]
        if body.get("speaker"):
            cmd += ["--speaker", str(body["speaker"])]
        if body.get("microphone"):
            cmd += ["--microphone", str(body["microphone"])]
        if body.get("participants"):
            cmd += ["--participants-json", json.dumps(body["participants"], ensure_ascii=False)]
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        CAPTURE_EVENTS = []
        CAPTURE_PROC = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        threading.Thread(target=_capture_reader, args=(CAPTURE_PROC,), daemon=True).start()
        time.sleep(0.8)
        return 200, {"status": "success", "capture": _capture_status()}


def _stop_capture():
    global CAPTURE_PROC
    with CAPTURE_LOCK:
        proc = CAPTURE_PROC
        if proc is None or proc.poll() is not None:
            return 200, {"status": "not_running", "capture": _capture_status()}
        try:
            proc.stdin.write("\n")
            proc.stdin.flush()
        except Exception:
            pass
    try:
        proc.wait(timeout=25)
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass
    return 200, {"status": "stopped", "capture": _capture_status()}


def _upload_meeting(handler, query_text):
    query = parse_qs(query_text)
    length = int(handler.headers.get("Content-Length") or "0")
    if length <= 0:
        raise ValueError("empty audio upload")
    if length > MAX_UPLOAD_BYTES:
        raise ValueError("audio upload exceeds 512 MB")
    audio = handler.rfile.read(length)
    if not audio:
        raise ValueError("empty audio upload")

    title = str(query.get("title", ["上传录音"])[0] or "上传录音").strip()
    date = str(query.get("date", [datetime.now().strftime("%Y-%m-%d")])[0] or datetime.now().strftime("%Y-%m-%d"))
    meeting_id = str(query.get("meeting_id", [""])[0] or f"upload-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
    filename = str(handler.headers.get("X-Filename") or "upload.wav")
    content_type = str(handler.headers.get("Content-Type") or "application/octet-stream")

    headers = {}
    wlk_token = os.environ.get("WLK_API_TOKEN", "")
    if wlk_token:
        headers["Authorization"] = f"Bearer {wlk_token}"

    def transcribe(response_format):
        return requests.post(
            WLK_TRANSCRIBE_URL,
            files={"file": (filename, audio, content_type)},
            data={"response_format": response_format},
            headers=headers,
            timeout=1800,
        )

    response = transcribe("diarized_json")
    if response.status_code in (400, 422) and "diarization" in response.text.lower():
        # Speaker separation is optional; keep uploads working when the local
        # WhisperLiveKit instance was started without --diarization.
        response = transcribe("verbose_json")
    if not response.ok:
        try:
            detail = response.json().get("detail") or response.text
        except Exception:
            detail = response.text
        raise RuntimeError(f"转写服务返回 {response.status_code}: {detail}")

    transcript = response.json()
    raw_segments = transcript.get("segments") or []
    segments = []
    for index, item in enumerate(raw_segments):
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        raw_speaker = item.get("speaker")
        speaker = f"说话人{raw_speaker}" if raw_speaker else "说话人1"
        segments.append(
            {
                "speaker": speaker,
                "start": float(item.get("start") or 0),
                "end": float(item.get("end") or item.get("start") or 0),
                "text": text,
            }
        )
    if not segments:
        raise RuntimeError("转写结果里没有可用的分段")

    participants = []
    if query.get("participants"):
        try:
            loaded = json.loads(query["participants"][0])
            if isinstance(loaded, list):
                participants = loaded
        except Exception:
            pass
    if not participants:
        # Provisional diarization labels (说话人A/说话人B/...) let the UI show
        # who spoke before the user replaces them with real names and roles.
        seen = list(dict.fromkeys(segment["speaker"] for segment in segments))
        participants = [{"speaker": speaker, "name": speaker, "role": ""} for speaker in seen]

    ingest_headers = {"Content-Type": "application/json; charset=utf-8"}
    ingest_token = os.environ.get("MEETING_INGEST_TOKEN", "")
    if ingest_token:
        ingest_headers["Authorization"] = f"Bearer {ingest_token}"
    ingest = requests.post(
        MEETING_INGEST_URL,
        json={
            "id": meeting_id,
            "title": title,
            "date": date,
            "source": "upload",
            "participants": participants,
            "segments": segments,
        },
        headers=ingest_headers,
        timeout=60,
    )
    if not ingest.ok:
        raise RuntimeError(f"会议入库失败：{ingest.text}")
    return {
        "status": "success",
        "meeting_id": meeting_id,
        "segments": len(segments),
        "duration": transcript.get("duration"),
        "text": transcript.get("text", ""),
    }


def _set_requirement_status(requirement_id, status):
    status = str(status or "").strip().lower()
    if status not in ("open", "done", "cancelled"):
        raise ValueError("requirement status must be open, done, or cancelled")
    registry = meeting._load_requirements_registry()
    found = None
    for requirement in registry.get("requirements", []):
        if str(requirement.get("id")) == str(requirement_id):
            found = requirement
            break
    if found is None:
        raise ValueError("requirement not found")
    found["status"] = status
    meeting._save_requirements_registry(registry)
    return {"status": "success", "requirement_id": requirement_id, "requirement_status": status}


def _set_task_status(task_id, body):
    status = str(body.get("status") or "").strip().lower()
    if status not in ("open", "done"):
        raise ValueError("task status must be open or done")
    meeting_id = str(body.get("meeting_id") or "")
    if not meeting_id:
        raise ValueError("meeting_id is required")
    structured = meeting._load_structured(meeting_id)
    if not structured:
        raise ValueError("meeting has no structured extraction")
    found = None
    for action in structured.get("action_items", []):
        if str(action.get("id")) == str(task_id):
            found = action
            break
    if found is None:
        raise ValueError("task not found")
    found["status"] = status
    path = meeting._structured_path(meeting_id)
    path.write_text(json.dumps(structured, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "success", "task_id": task_id, "task_status": status, "meeting_id": meeting_id}


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load_chat_store() -> dict:
    if not CHAT_SESSIONS_PATH.exists():
        return {"sessions": []}
    try:
        data = json.loads(CHAT_SESSIONS_PATH.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), list):
            return data
    except Exception:
        pass
    return {"sessions": []}


def _save_chat_store(store: dict) -> None:
    CHAT_SESSIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHAT_SESSIONS_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _session_summary(session: dict) -> dict:
    return {
        "id": session.get("id", ""),
        "title": session.get("title") or "新会话",
        "created_at": session.get("created_at", ""),
        "updated_at": session.get("updated_at", ""),
        "message_count": len(session.get("messages") or []),
    }


def _create_chat_session(title: str = "新会话") -> dict:
    now = _now_iso()
    return {
        "id": f"chat-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "title": title,
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }


def _list_chat_sessions() -> dict:
    with CHAT_LOCK:
        store = _load_chat_store()
    rows = [_session_summary(session) for session in store.get("sessions", [])]
    rows.sort(key=lambda row: row.get("updated_at", ""), reverse=True)
    return {"sessions": rows}


def _create_chat_session_endpoint() -> dict:
    with CHAT_LOCK:
        store = _load_chat_store()
        session = _create_chat_session()
        store["sessions"].append(session)
        _save_chat_store(store)
    return {"status": "success", "session": session}


def _get_chat_session(session_id: str) -> dict:
    with CHAT_LOCK:
        store = _load_chat_store()
        for session in store.get("sessions", []):
            if str(session.get("id")) == str(session_id):
                return {"status": "success", "session": session}
    raise ValueError("chat session not found")


def _delete_chat_session(session_id: str) -> dict:
    with CHAT_LOCK:
        store = _load_chat_store()
        before = len(store.get("sessions", []))
        store["sessions"] = [
            session for session in store.get("sessions", [])
            if str(session.get("id")) != str(session_id)
        ]
        if len(store["sessions"]) == before:
            raise ValueError("chat session not found")
        _save_chat_store(store)
    return {"status": "success"}


def _chat_with_session(body: dict) -> dict:
    message = str(body.get("message") or "").strip()
    if not message:
        raise ValueError("message is required")
    requested_id = str(body.get("session_id") or "").strip()
    with CHAT_LOCK:
        store = _load_chat_store()
        session = None
        if requested_id:
            session = next(
                (item for item in store.get("sessions", []) if str(item.get("id")) == requested_id),
                None,
            )
        if session is None:
            session = _create_chat_session()
            if requested_id:
                session["id"] = requested_id
            store["sessions"].append(session)
        if (session.get("title") or "新会话") == "新会话":
            one_line = " ".join(message.split())
            session["title"] = one_line[:28] + ("…" if len(one_line) > 28 else "")
        now = _now_iso()
        session.setdefault("messages", []).append(
            {"role": "user", "content": message, "created_at": now}
        )
        session["updated_at"] = now
        session_id = str(session["id"])
        _save_chat_store(store)

    result = _proxy_chat({**body, "session_id": session_id})
    assistant = str(result.get("message") or "")
    with CHAT_LOCK:
        store = _load_chat_store()
        session = next(
            (item for item in store.get("sessions", []) if str(item.get("id")) == session_id),
            None,
        )
        if session is None:
            raise ValueError("chat session disappeared")
        now = _now_iso()
        session.setdefault("messages", []).append(
            {"role": "assistant", "content": assistant, "created_at": now}
        )
        session["updated_at"] = now
        _save_chat_store(store)
        title = session.get("title") or "新会话"
    return {
        "status": "success",
        "session_id": session_id,
        "message": assistant,
        "title": title,
        "updated_at": now,
    }


def _proxy_chat(body):
    message = str(body.get("message") or "").strip()
    if not message:
        raise ValueError("message is required")
    config_path = HERE.parent / "config.json"
    token = os.environ.get("COWAGENT_API_TOKEN", "")
    model = "deepseek-flash"
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
        token = token or str(cfg.get("external_api_token") or "")
        model = str(cfg.get("model") or model)
    except Exception:
        pass
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": message}],
        "stream": False,
    }
    if body.get("session_id"):
        payload["conversation_id"] = str(body["session_id"])
    request = urllib.request.Request(
        "http://127.0.0.1:9899/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token}" if token else "",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        data = json.loads(response.read().decode("utf-8"))
    message_out = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    return {"status": "success", "message": message_out, "raw": data}


class Handler(BaseHTTPRequestHandler):
    server_version = "CowMeetingAPI/1.0"

    def _cors(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()

    def do_OPTIONS(self):
        self._cors()

    def _error(self, status, message):
        _json_response(self, status, {"status": "error", "message": str(message)})

    def _handle_get(self, path, query):
        if path == "/api/health":
            return 200, {"status": "ok", "service": "meeting-frontend-api", "port": PORT}
        if path == "/api/meetings":
            return 200, _as_obj(meeting.meeting_list())
        m = re.fullmatch(r"/api/meetings/([^/]+)", path)
        if m:
            return 200, _as_obj(meeting.meeting_get(m.group(1)))
        m = re.fullmatch(r"/api/meetings/([^/]+)/minutes", path)
        if m:
            data = _as_obj(meeting.meeting_get(m.group(1)))
            md = data.get("minutes_markdown")
            return 200, {"status": "success" if md else "not_found", "minutes_markdown": md}
        m = re.fullmatch(r"/api/meetings/([^/]+)/structured", path)
        if m:
            return 200, _as_obj(meeting.meeting_get_structured(m.group(1)))
        m = re.fullmatch(r"/api/meetings/([^/]+)/stats", path)
        if m:
            return 200, _as_obj(meeting.meeting_speaker_stats(m.group(1)))
        if path == "/api/requirements":
            return 200, _as_obj(meeting.meeting_requirements(
                customer=query.get("customer", [""])[0],
                query=query.get("query", [""])[0],
                include_closed=query.get("include_closed", ["false"])[0].lower() == "true",
            ))
        if path == "/api/requirements/changes":
            return 200, _as_obj(meeting.meeting_requirement_changes(
                customer=query.get("customer", [""])[0],
                query=query.get("query", [""])[0],
                limit=int(query.get("limit", ["20"])[0]),
            ))
        if path == "/api/tasks":
            return 200, _as_obj(meeting.meeting_tasks(
                owner=query.get("owner", [""])[0],
                assigned_by=query.get("assigned_by", [""])[0],
                query=query.get("query", [""])[0],
                status=query.get("status", [""])[0],
                limit=int(query.get("limit", ["50"])[0]),
            ))
        if path == "/api/decisions":
            return 200, _as_obj(meeting.meeting_decisions(
                query=query.get("query", [""])[0],
                limit=int(query.get("limit", ["50"])[0]),
            ))
        if path == "/api/chat/sessions":
            return 200, _list_chat_sessions()
        m = re.fullmatch(r"/api/chat/sessions/([^/]+)", path)
        if m:
            return 200, _get_chat_session(m.group(1))
        if path == "/api/capture/status":
            return 200, _capture_status()
        return 404, {"status": "error", "message": "not found"}

    def _handle_post(self, path, body):
        if path == "/api/capture/start":
            status, data = _start_capture(body)
            return status, data
        if path == "/api/capture/stop":
            return _stop_capture()
        m = re.fullmatch(r"/api/requirements/([^/]+)/status", path)
        if m:
            return 200, _set_requirement_status(m.group(1), body.get("status"))
        m = re.fullmatch(r"/api/tasks/([^/]+)/status", path)
        if m:
            return 200, _set_task_status(m.group(1), body)
        m = re.fullmatch(r"/api/meetings/([^/]+)/minutes/compile", path)
        if m:
            return 200, _as_obj(meeting.meeting_compile_minutes(
                m.group(1), extract_structured=bool(body.get("extract_structured", True))
            ))
        m = re.fullmatch(r"/api/meetings/([^/]+)/minutes/save", path)
        if m:
            return 200, _as_obj(meeting.meeting_save_minutes(
                m.group(1),
                str(body.get("markdown") or ""),
                confirmed=bool(body.get("confirmed", False)),
                export_docx=bool(body.get("export_docx", True)),
            ))
        m = re.fullmatch(r"/api/meetings/([^/]+)/minutes/export", path)
        if m:
            return 200, _as_obj(meeting.meeting_export_minutes(
                m.group(1), format=str(body.get("format") or "docx")
            ))
        m = re.fullmatch(r"/api/meetings/([^/]+)/structured/extract", path)
        if m:
            return 200, _as_obj(meeting.meeting_extract_structured(m.group(1)))
        m = re.fullmatch(r"/api/meetings/([^/]+)/speakers", path)
        if m:
            return 200, _as_obj(meeting.meeting_map_speaker(
                m.group(1),
                speaker=str(body.get("speaker") or ""),
                name=str(body.get("name") or ""),
                role=str(body.get("role") or ""),
            ))
        if path == "/api/chat/sessions":
            return 200, _create_chat_session_endpoint()
        if path == "/api/chat":
            return 200, _chat_with_session(body)
        return 404, {"status": "error", "message": "not found"}

    def _serve_frontend(self, path):
        rel = path.lstrip("/") or "index.html"
        target = (FRONTEND_DIST / rel).resolve()
        if not target.is_file() or FRONTEND_DIST.resolve() not in target.parents:
            # The app uses query-string routing; a missing asset path should
            # still surface rather than silently returning the HTML shell.
            if Path(rel).suffix:
                raise FileNotFoundError(rel)
            target = FRONTEND_DIST / "index.html"
        if not target.is_file():
            raise FileNotFoundError("frontend build not found; run npm run build")
        body = target.read_bytes()
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Cache-Control",
            "no-cache" if target.name == "index.html" else "public, max-age=31536000, immutable",
        )
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        try:
            if not parsed.path.startswith("/api"):
                self._serve_frontend(parsed.path)
                return
            status, data = self._handle_get(parsed.path.rstrip("/") or "/", parse_qs(parsed.query))
            _json_response(self, status, data)
        except Exception as exc:
            self._error(400, exc)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path.rstrip("/") == "/api/meetings/upload":
                _json_response(self, 200, _upload_meeting(self, parsed.query))
                return
            body = _read_json(self)
            status, data = self._handle_post(parsed.path.rstrip("/"), body)
            _json_response(self, status, data)
        except Exception as exc:
            self._error(400, exc)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        try:
            m = re.fullmatch(r"/api/chat/sessions/([^/]+)", parsed.path.rstrip("/"))
            if not m:
                raise ValueError("not found")
            _json_response(self, 200, _delete_chat_session(m.group(1)))
        except Exception as exc:
            self._error(400, exc)

    def log_message(self, fmt, *args):
        print(f"[frontend-api] {self.address_string()} {fmt % args}", flush=True)


def main():
    print(f"[frontend-api] http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
