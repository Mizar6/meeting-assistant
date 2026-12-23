# Meeting Agent Extension for CowAgent

This folder adds the meeting-specific data layer to CowAgent. Recording and
transcription stay outside this layer; they only need to produce a meeting
JSON file.

## Data layout

`~/cow/meetings/<meeting-id>.json`:

```json
{
  "id": "2026-12-23-customer-review",
  "title": "客户需求评审",
  "date": "2026-12-23",
  "source": "whisperlivekit",
  "participants": [
    {"name": "张三", "role": "产品经理", "speaker": "说话人1"}
  ],
  "segments": [
    {"speaker": "说话人1", "start": 0, "end": 5, "text": "……"}
  ]
}
```

`start`/`end` are seconds. Missing timestamps or speakers are allowed; the
speaker statistics tool then explicitly reports that statistics are unavailable.

## MCP tools

`meeting/server.py` exposes:

- `meeting_list`
- `meeting_get`
- `meeting_search`
- `meeting_speaker_stats`
- `meeting_map_speaker` (map a WhisperLiveKit speaker id to a name/role)
- `meeting_compile_minutes` (calls a dedicated local model with the transcript and
  stats, without tools; returns Markdown and by default also runs
  `meeting_extract_structured`)
- `meeting_save_minutes` (requires `confirmed=true`; writes Markdown and by
  default a Word `.docx`)
- `meeting_export_minutes` (export the saved minutes as `docx` or `md`)
- `meeting_extract_structured` (requirements, action items, decisions, questions,
  risks; updates the cross-meeting requirement registry)
- `meeting_get_structured`
- `meeting_requirements`
- `meeting_requirement_changes`
- `meeting_tasks`
- `meeting_decisions`

The compiler uses `MEETING_LLM_MODEL` (default `deepseek-flash`) and
`MEETING_LLM_API_BASE` (default `https://api.deepseek.com/v1`). It reads the
API key from `MEETING_LLM_API_KEY`, then `DEEPSEEK_API_KEY`, then
`config.json`'s `deepseek_api_key`. It truncates a transcript at 6000
characters by default; override with `MEETING_COMPILER_MAX_TRANSCRIPT_CHARS`.

CowAgent is also configured to use the DeepSeek provider (`deepseek-flash`) for
the web console / external API chat, so the compiler and the meeting Q&A share
the same API model.

Register it in `~/cow/mcp.json`; see the file in this workspace.

## Importing a transcript

### Automatic HTTP ingest

The recording/transcription layer can POST a meeting package to
`http://127.0.0.1:8765/ingest` (the ingest server is started by
`start-cowagent.ps1`):

```json
{
  "id": "2026-12-23-customer-review",
  "title": "客户需求评审",
  "date": "2026-12-23",
  "participants": [{"name": "张三", "role": "产品经理", "speaker": "说话人1"}],
  "segments": [{"speaker": "说话人1", "start": 0, "end": 5, "text": "……"}]
}
```

`segments` may be replaced by `lines` (WhisperLiveKit-style output). Start/end
can be seconds or strings such as `00:13.95`. Health check:
`GET http://127.0.0.1:8765/health`.

### WhisperLiveKit automatic sink

WhisperLiveKit's `/asr` websocket can POST finished sessions automatically when
started with `WLK_INGEST_URL=http://127.0.0.1:8765/ingest`.
`C:\Users\lucifer\Desktop\WhisperLiveKit\start-wlk.ps1` sets this and starts the
server. The client can add these query parameters when opening the socket:

```text
meeting_id=<id>&title=<title>&date=YYYY-MM-DD
```

`participants` is an optional URL-encoded JSON array. The final cumulative
`lines` are posted when the session finishes.

If the WhisperLiveKit environment was rebuilt, install the diarization extra
with `uv sync --extra cpu --extra funasr --extra diarization-sortformer`.

The start script enables Sortformer diarization on CPU:

```text
--diarization --diarization-backend sortformer
```

If names are not known at record time, call `meeting_map_speaker` later (for
example speaker `1` → 张三 / 产品经理). `meeting_speaker_stats` then uses those
names.

Set `MEETING_INGEST_TOKEN` to require `Authorization: Bearer <token>`.

### Manual file import

Use `meeting/import_transcript.py` for a JSON/JSONL file exported by the
recording or transcription layer:

```powershell
python meeting/import_transcript.py `
  --input transcript.json `
  --id 2026-12-23-customer-review `
  --title "客户需求评审" `
  --date 2026-12-23 `
  --participant "说话人1=张三:产品经理" `
  --participant "说话人2=李四:研发"
```

The importer accepts numeric timestamps or strings such as `00:13.95` and
`0:00:13.95`.

## Structured tracking

`meeting_extract_structured` writes `<meeting-id>.structured.json` and updates
`requirements.json`. Requirements have stable ids and a history of
`new`/`modified`/`cancelled`/`mentioned` events; action items and decisions are
kept per meeting and aggregated by `meeting_tasks` / `meeting_decisions`.
`meeting_requirement_changes` is the query for "客户需求更新了哪些".

## Skills

- `skills/meeting-minutes`: structured minutes with evidence and speaker stats.
- `skills/meeting-qa`: read-only, cross-meeting questions with citations.

## Start

Run `start.ps1` in the repository root (or double-click `启动会议助手.bat`).
It starts WhisperLiveKit, the ingest service, the meeting API, and CowAgent;
the meeting workspace is at `http://127.0.0.1:8770/`.

## Windows capture client

`meeting/capture_client.py` is the deployable capture layer. It uses Windows
WASAPI loopback (system audio) plus the default microphone, mixes them, and
streams 16 kHz mono PCM to WhisperLiveKit. It needs **no virtual audio cable or
VoiceMeeter**.

```powershell
cd C:\Users\lucifer\Desktop\CowAgent
.\.venv\Scripts\python.exe meeting\capture_client.py --list-devices
.\.venv\Scripts\python.exe meeting\capture_client.py `
  --meeting-id 2026-12-23-customer-review `
  --title "客户需求评审" `
  --date 2026-12-23 `
  --speaker "Realtek Digital Output" `
  --microphone "Microphone"
```

Default behavior records immediately and stops when Enter is sent on stdin.
`--seconds 30` is useful for tests. The process writes JSON event lines to stdout:

```json
{"event":"starting","meeting_id":"..."}
{"event":"recording","meeting_id":"..."}
{"event":"stopped","meeting_id":"..."}
```

The script uses `soundcard`, `numpy`, and `websocket-client`; see
`meeting/requirements-capture.txt`. If the target PC has no physical output
device or the microphone is unavailable, choose devices with `--speaker` /
`--microphone` from `--list-devices`.

On a machine with no active speaker/headphone endpoint (for example a headless
server), WASAPI loopback can return silence. Use a normal Windows desktop with a
working output device for real meeting capture.

## Frontend REST API

`meeting/frontend_api.py` runs on `http://127.0.0.1:8770` (started by
`start-cowagent.ps1`). Responses are JSON and CORS `*` is enabled for local
frontend development.

Read endpoints:

```text
GET /api/health
GET /api/meetings
GET /api/meetings/{id}
GET /api/meetings/{id}/minutes
GET /api/meetings/{id}/structured
GET /api/meetings/{id}/stats
GET /api/requirements?customer=&query=&include_closed=
GET /api/requirements/changes?customer=&query=&limit=
GET /api/tasks?owner=&assigned_by=&query=&status=&limit=
GET /api/decisions?query=&limit=
GET /api/chat/sessions
GET /api/chat/sessions/{id}
GET /api/capture/status
```

Write endpoints:

```text
POST /api/capture/start
  {"meeting_id":"...","title":"...","date":"YYYY-MM-DD",
   "speaker":"...","microphone":"...","participants":[...]}

POST /api/capture/stop
POST /api/meetings/upload?title=...&date=YYYY-MM-DD
  body: raw audio bytes (Content-Type: audio/wav or similar)
POST /api/meetings/{id}/minutes/compile   {"extract_structured": true}
POST /api/meetings/{id}/minutes/save      {"markdown":"...","confirmed":true,"export_docx":true}
POST /api/meetings/{id}/minutes/export    {"format":"docx"|"md"}
POST /api/meetings/{id}/structured/extract
POST /api/meetings/{id}/speakers          {"speaker":"1","name":"张三","role":"产品经理"}
POST /api/requirements/{id}/status         {"status":"open"|"done"|"cancelled"}
POST /api/tasks/{id}/status                {"meeting_id":"...","status":"open"|"done"}
POST /api/chat/sessions
DELETE /api/chat/sessions/{id}
POST /api/chat                            {"message":"...","session_id":"optional"}
```

`minutes/compile`, `structured/extract`, and `chat` may take 1-2 minutes on the
local 8B model; set frontend request timeouts accordingly. The 14 MCP tools are
still available to CowAgent but are not exposed directly over HTTP.

Chat sessions are stored in `~/cow/chat_sessions.json` so switching pages or
reloading does not drop the history. Each session id is also sent to CowAgent as
`conversation_id`, keeping the agent context separated per conversation. A
session is auto-titled from its first user message.

The upload endpoint forwards the audio bytes to WhisperLiveKit's
`/v1/audio/transcriptions` endpoint with `response_format=diarized_json`, then
writes the timestamped segments into the meeting store. If the running
WhisperLiveKit instance has no diarization enabled, the API retries with
`verbose_json` and keeps all speakers under one provisional label. The frontend
uses this endpoint and then optionally calls `minutes/compile` to produce the
minutes and structured extraction in one flow.

## Seed data

`meeting/seed_public_samples.py` writes four demonstration meetings plus their
structured extractions and cross-meeting requirement history. The scenarios are
adapted from public meeting-minutes samples:

- https://github.com/asgard-ai-platform/skills/blob/main/ops-meeting-minutes/examples/sample_scenario.md
- https://github.com/tommy-ca/notion-skills/blob/main/plugins/notion-skills/skills/knowledge-capture/examples/example-meeting-summary.md
- https://github.com/coleam00/ottomator-agents/blob/main/docling-rag-agent/docling_basics/output/output_meeting-notes-2025-01-08.md

Run it once after installing:

```powershell
cd C:\Users\lucifer\Desktop\CowAgent
.\.venv\Scripts\python.exe meeting\seed_public_samples.py
```

The script is idempotent for its own meeting IDs and merges requirement history
into `requirements.json`; it does not delete existing meetings.

The old CowAgent console shell is no longer user-facing: visiting `9899` now
redirects to the meeting workspace at `8770`. The old console’s logs,
integrations, and config pages were removed from its menu and templates, and
the remaining backend APIs on `9899` (including `/v1/chat/completions`) stay
available for the new workspace.

## Permissions

CowAgent is running in `workspace-write` permission mode. Recording and
transcription are on the host; this extension never enables shell execution or
a sandbox. Outbound or irreversible actions should remain behind human
approval.
