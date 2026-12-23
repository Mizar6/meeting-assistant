"""Meeting data MCP server for CowAgent.

Read-only access to meeting transcripts plus a guarded save-minutes tool.
Data lives in MEETING_DATA_DIR (default ~/cow/meetings) as JSON files.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
import uuid
from pathlib import Path
from typing import Any

import json_repair

from mcp.server.mcpserver import MCPServer

DATA_DIR = Path(
    os.environ.get("MEETING_DATA_DIR")
    or (Path.home() / "cow" / "meetings")
).expanduser()

mcp = MCPServer("meeting")


def _safe_id(meeting_id: str) -> str:
    cleaned = "".join(c for c in (meeting_id or "") if c.isalnum() or c in "-_")
    if not cleaned:
        raise ValueError("meeting_id is required")
    return cleaned


def _files() -> list[Path]:
    if not DATA_DIR.exists():
        return []
    return sorted(
        (
            p for p in DATA_DIR.glob("*.json")
            if p.name != "requirements.json"
            and not p.name.endswith((".minutes.json", ".structured.json"))
        ),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def _load(meeting_id: str) -> dict[str, Any]:
    path = DATA_DIR / f"{_safe_id(meeting_id)}.json"
    if not path.exists():
        raise ValueError(f"meeting not found: {meeting_id}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _minutes_path(meeting_id: str) -> Path:
    return DATA_DIR / f"{_safe_id(meeting_id)}.minutes.md"


def _structured_path(meeting_id: str) -> Path:
    return DATA_DIR / f"{_safe_id(meeting_id)}.structured.json"


def _requirements_path() -> Path:
    return DATA_DIR / "requirements.json"


def _load_requirements_registry() -> dict[str, Any]:
    path = _requirements_path()
    if not path.exists():
        return {"requirements": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("requirements"), list):
            return data
    except Exception:
        pass
    return {"requirements": []}


def _save_requirements_registry(registry: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _requirements_path().write_text(
        json.dumps(registry, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_structured(meeting_id: str) -> dict[str, Any]:
    path = _structured_path(meeting_id)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _fmt_time(seconds: float | int | None) -> str:
    if seconds is None:
        return "??:??"
    seconds = max(0, float(seconds))
    minutes, secs = divmod(int(round(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _query_terms(query: str) -> list[str]:
    """A small, dependency-free tokenizer that works for Chinese and English.

    Chinese runs are split into character bigrams so a natural-language query
    like "客户需求更新" can still match a transcript that says "客户要求...".
    """
    terms: list[str] = []
    for run in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+", query.lower()):
        if re.fullmatch(r"[A-Za-z0-9_]+", run):
            terms.append(run)
        elif len(run) <= 2:
            terms.append(run)
        else:
            terms.extend(run[i:i + 2] for i in range(len(run) - 1))
    return list(dict.fromkeys(terms))


def _speaker_label(meeting: dict[str, Any], speaker: str) -> str:
    for person in meeting.get("participants") or []:
        if person.get("speaker") == speaker and person.get("name"):
            return f"{person['name']}（{person.get('role', '')}）" if person.get("role") else person["name"]
    return speaker or "未标注"


def _speaker_stats(meeting: dict[str, Any]) -> dict[str, Any]:
    segments = meeting.get("segments") or []
    usable = [
        s for s in segments
        if isinstance(s, dict)
        and s.get("start") is not None
        and s.get("end") is not None
        and s.get("speaker")
    ]
    if not usable:
        return {
            "available": False,
            "reason": "转写缺少发言人或起止时间，无法计算精确统计",
        }

    per: dict[str, dict[str, float]] = {}
    total_duration = 0.0
    for seg in sorted(usable, key=lambda s: float(s["start"])):
        dur = max(0.0, float(seg["end"]) - float(seg["start"]))
        total_duration += dur
        speaker = str(seg["speaker"])
        item = per.setdefault(speaker, {"duration": 0.0, "count": 0, "last_end": -999.0})
        start = float(seg["start"])
        if start - item["last_end"] > 1.0:
            item["count"] += 1
        item["duration"] += dur
        item["last_end"] = float(seg["end"])

    rows = []
    for speaker, item in per.items():
        rows.append(
            {
                "speaker": speaker,
                "name": _speaker_label(meeting, speaker),
                "speaking_count": int(item["count"]),
                "duration_seconds": round(item["duration"], 2),
                "duration": _fmt_time(item["duration"]),
                "ratio": round(item["duration"] / total_duration, 4) if total_duration else 0.0,
            }
        )
    rows.sort(key=lambda r: r["duration_seconds"], reverse=True)
    return {
        "available": True,
        "total_speaking_seconds": round(total_duration, 2),
        "stats": rows,
    }


@mcp.tool()
def meeting_list() -> str:
    """列出本地会议。返回 id、标题、日期、参会人数和是否有纪要。"""
    rows = []
    for path in _files():
        try:
            meeting = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        rows.append(
            {
                "id": meeting.get("id") or path.stem,
                "title": meeting.get("title", ""),
                "date": meeting.get("date", ""),
                "participants": len(meeting.get("participants") or []),
                "has_minutes": _minutes_path(path.stem).exists(),
            }
        )
    rows.sort(key=lambda item: str(item.get("date") or ""), reverse=True)
    return json.dumps({"meetings": rows}, ensure_ascii=False)


@mcp.tool()
def meeting_get(meeting_id: str) -> str:
    """读取一场会议的完整信息、逐段转写和已有纪要。meeting_id 来自 meeting_list。"""
    meeting = _load(meeting_id)
    minutes_file = _minutes_path(meeting_id)
    result = {
        "meeting": meeting,
        "minutes_markdown": minutes_file.read_text(encoding="utf-8-sig") if minutes_file.exists() else None,
    }
    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
def meeting_search(query: str, meeting_id: str = "", limit: int = 10) -> str:
    """在会议转写中按关键词搜索，返回带会议 id、说话人、时间的原文片段。"""
    query = (query or "").strip()
    if not query:
        return json.dumps({"matches": [], "error": "query is required"}, ensure_ascii=False)
    if meeting_id:
        meetings = [_load(meeting_id)]
    else:
        meetings = []
        for path in _files():
            try:
                meetings.append(json.loads(path.read_text(encoding="utf-8-sig")))
            except Exception:
                continue
    terms = _query_terms(query)
    matches = []
    for meeting in meetings:
        mid = str(meeting.get("id") or "")
        for seg in meeting.get("segments") or []:
            text = str(seg.get("text", ""))
            haystack = text.lower()
            score = sum(1 for term in terms if term in haystack)
            if score == 0:
                continue
            matches.append(
                {
                    "meeting_id": mid,
                    "meeting_title": meeting.get("title", ""),
                    "speaker": _speaker_label(meeting, str(seg.get("speaker", ""))),
                    "start": _fmt_time(seg.get("start")),
                    "end": _fmt_time(seg.get("end")),
                    "text": text,
                    "score": score,
                }
            )
    matches.sort(key=lambda m: (-m["score"], m["meeting_id"], m["start"]))
    return json.dumps({"matches": matches[: max(1, int(limit))]}, ensure_ascii=False)


@mcp.tool()
def meeting_map_speaker(meeting_id: str, speaker: str, name: str, role: str = "") -> str:
    """给会议里的某个说话人编号映射姓名和职位；可反复调用。speaker 例如 "1" / "2"。"""
    meeting = _load(meeting_id)
    speaker = str(speaker or "").strip()
    name = str(name or "").strip()
    role = str(role or "").strip()
    if not speaker or not name:
        return json.dumps(
            {"status": "error", "message": "speaker 和 name 不能为空"},
            ensure_ascii=False,
        )
    participants = meeting.get("participants") or []
    found = False
    for person in participants:
        if str(person.get("speaker")) == speaker:
            person["name"] = name
            person["role"] = role
            found = True
            break
    if not found:
        participants.append({"speaker": speaker, "name": name, "role": role})
    meeting["participants"] = participants
    path = DATA_DIR / f"{_safe_id(meeting_id)}.json"
    path.write_text(json.dumps(meeting, ensure_ascii=False, indent=2), encoding="utf-8")
    return json.dumps(
        {"status": "success", "meeting_id": meeting_id, "participants": participants},
        ensure_ascii=False,
    )


@mcp.tool()
def meeting_speaker_stats(meeting_id: str) -> str:
    """按说话人计算发言次数、总时长和占比；没有时间戳/说话人时明确返回不可用。"""
    meeting = _load(meeting_id)
    return json.dumps(_speaker_stats(meeting), ensure_ascii=False)


def _strip_code_fence(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return text


def _compiler_prompt(meeting: dict[str, Any]) -> tuple[str, bool]:
    segments = meeting.get("segments") or []
    lines = []
    for seg in segments:
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        speaker = _speaker_label(meeting, str(seg.get("speaker") or ""))
        start = _fmt_time(seg.get("start"))
        end = _fmt_time(seg.get("end"))
        lines.append(f"[{start}-{end}] {speaker}：{text}")
    transcript = "\n".join(lines)
    truncated = False
    limit = int(os.environ.get("MEETING_COMPILER_MAX_TRANSCRIPT_CHARS", "6000"))
    if len(transcript) > limit:
        transcript = transcript[:limit] + "\n[转写过长，已截断]"
        truncated = True

    participants = []
    for person in meeting.get("participants") or []:
        participants.append(
            f"{person.get('name', '')}（{person.get('role', '')}，{person.get('speaker', '')}）"
        )
    stats = _speaker_stats(meeting)
    stats_text = json.dumps(stats, ensure_ascii=False, indent=2)

    prompt = f"""你是会议纪要编译器。请只根据下面的会议信息、转写和发言统计，输出一份完整的中文 Markdown 会议纪要。不要使用任何工具，不要编造，不要输出分析过程。

必须包含这些部分：
1. 会议基本信息
2. 参会人与发言统计（直接采用给定统计，不要自行重新估算）
3. 议题与结论（每个议题分别写：讨论摘要、结论、分歧、已确定的决策、未定事项、原文引用）
4. 已确定的决策
5. 未确定事项
6. 行动项（谁、做什么、截止时间、谁交代的、原文引用）
7. 客户需求变更（新增/修改/取消；没有就写“未提及”）
8. 遗留问题/风险

规则：
- 每条结论、决策、行动项尽量附上原文时间引用，例如 [00:12:31-00:13:05]。
- 没有依据的内容写“未明确”，不要把推测写成事实。
- 只根据给定材料生成；材料里没有的信息不要补。
- 直接输出 Markdown 正文，不要代码围栏，不要前言和解释。

会议基本信息：
- 标题：{meeting.get('title', '')}
- 日期：{meeting.get('date', '')}
- 会议 ID：{meeting.get('id', '')}
- 参会人：{'；'.join(participants) if participants else '未提供'}

转写：
{transcript}

发言统计：
{stats_text}
"""
    return prompt, truncated


def _llm_api_key() -> str:
    key = os.environ.get("MEETING_LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY") or ""
    if key:
        return key
    try:
        config_path = Path(__file__).resolve().parent.parent / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
        return str(config.get("deepseek_api_key") or config.get("open_ai_api_key") or "")
    except Exception:
        return ""


def _call_compiler(prompt: str) -> str:
    api_base = os.environ.get("MEETING_LLM_API_BASE", "https://api.deepseek.com/v1").rstrip("/")
    model = os.environ.get("MEETING_LLM_MODEL", "deepseek-flash")
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    headers = {"Content-Type": "application/json; charset=utf-8"}
    api_key = _llm_api_key()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        f"{api_base}/chat/completions",
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=420) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return str(payload["choices"][0]["message"]["content"] or "")


@mcp.tool()
def meeting_compile_minutes(meeting_id: str, extract_structured: bool = True) -> str:
    """用专用编译器生成结构化会议纪要并返回 Markdown 正文；默认同时抽取需求/任务/决策等结构化数据。"""
    meeting = _load(meeting_id)
    prompt, truncated = _compiler_prompt(meeting)
    try:
        minutes = _strip_code_fence(_call_compiler(prompt))
    except Exception as exc:
        return json.dumps(
            {"status": "error", "message": f"纪要编译失败：{exc}"},
            ensure_ascii=False,
        )
    extraction = None
    if extract_structured:
        try:
            extraction = json.loads(meeting_extract_structured(meeting_id))
        except Exception as exc:
            extraction = {"status": "error", "message": f"结构化抽取失败：{exc}"}
    return json.dumps(
        {
            "status": "success",
            "meeting_id": meeting_id,
            "transcript_truncated": truncated,
            "minutes_markdown": minutes,
            "structured": extraction,
        },
        ensure_ascii=False,
    )


def _add_inline_markdown(paragraph, text: str) -> None:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text or "")
    text = text.replace("`", "")
    bold = False
    for part in text.split("**"):
        if part:
            run = paragraph.add_run(part)
            run.bold = bold
        bold = not bold


def _markdown_to_docx(markdown: str, path: Path) -> None:
    from docx import Document

    doc = Document()
    lines = (markdown or "").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            for item in code:
                p = doc.add_paragraph()
                run = p.add_run(item)
                run.font.name = "Consolas"
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if cells and not all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                width = max(len(row) for row in rows)
                table = doc.add_table(rows=len(rows), cols=width)
                table.style = "Table Grid"
                for r, row in enumerate(rows):
                    for c, value in enumerate(row):
                        cell = table.cell(r, c)
                        cell.text = ""
                        _add_inline_markdown(cell.paragraphs[0], value)
            continue
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            title = stripped[level:].strip()
            doc.add_heading(title, level=min(level, 4))
        elif re.match(r"^\s*[-*]\s+", line):
            paragraph = doc.add_paragraph(style="List Bullet")
            _add_inline_markdown(paragraph, re.sub(r"^\s*[-*]\s+", "", line))
        elif re.match(r"^\s*\d+[.)]\s+", line):
            paragraph = doc.add_paragraph(style="List Number")
            _add_inline_markdown(paragraph, re.sub(r"^\s*\d+[.)]\s+", "", line))
        elif stripped:
            paragraph = doc.add_paragraph()
            _add_inline_markdown(paragraph, stripped)
        i += 1
    doc.save(str(path))


@mcp.tool()
def meeting_save_minutes(meeting_id: str, markdown: str, confirmed: bool = False, export_docx: bool = True) -> str:
    """保存纪要正文到本地，并默认同时生成 Word(.docx)。必须先向用户展示正文并得到明确同意，再把 confirmed 设为 true。"""
    if not confirmed:
        return json.dumps(
            {
                "status": "needs_confirmation",
                "message": "尚未确认。请先向用户展示纪要正文并得到明确同意，再以 confirmed=true 重试。",
            },
            ensure_ascii=False,
        )
    body = (markdown or "").strip()
    if len(body) < 200 or not body.lstrip().startswith("#"):
        return json.dumps(
            {"status": "invalid_content", "message": "纪要内容为空、过短或缺少标题，未保存。"},
            ensure_ascii=False,
        )
    _load(meeting_id)
    md_path = _minutes_path(meeting_id)
    md_path.write_text(markdown, encoding="utf-8")
    result = {"status": "saved", "markdown": str(md_path)}
    if export_docx:
        docx_path = md_path.with_suffix(".docx")
        _markdown_to_docx(markdown, docx_path)
        result["docx"] = str(docx_path)
    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
def meeting_export_minutes(meeting_id: str, format: str = "docx") -> str:
    """把已保存的纪要导出为 docx 或 md。format 支持 docx / md。"""
    md_path = _minutes_path(meeting_id)
    if not md_path.exists():
        return json.dumps(
            {"status": "not_found", "message": "还没有已保存的纪要，请先生成并保存。"},
            ensure_ascii=False,
        )
    fmt = (format or "docx").lower().strip()
    if fmt == "md":
        return json.dumps({"status": "success", "path": str(md_path)}, ensure_ascii=False)
    if fmt != "docx":
        return json.dumps({"status": "error", "message": "format 只支持 docx 或 md"}, ensure_ascii=False)
    markdown = md_path.read_text(encoding="utf-8-sig")
    docx_path = md_path.with_suffix(".docx")
    _markdown_to_docx(markdown, docx_path)
    return json.dumps({"status": "success", "path": str(docx_path)}, ensure_ascii=False)


def _extraction_prompt(meeting: dict[str, Any], existing: list[dict[str, Any]]) -> tuple[str, bool]:
    segments = meeting.get("segments") or []
    lines = []
    for seg in segments:
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        speaker = _speaker_label(meeting, str(seg.get("speaker") or ""))
        lines.append(f"[{_fmt_time(seg.get('start'))}-{_fmt_time(seg.get('end'))}] {speaker}：{text}")
    transcript = "\n".join(lines)
    truncated = False
    limit = int(os.environ.get("MEETING_EXTRACTOR_MAX_TRANSCRIPT_CHARS", "9000"))
    if len(transcript) > limit:
        transcript = transcript[:limit] + "\n[转写过长，已截断]"
        truncated = True

    existing_json = json.dumps(existing[:120], ensure_ascii=False, indent=2)
    prompt = f"""你是会议信息抽取器。请只根据下面的会议转写，输出一个合法 JSON 对象。不要输出 Markdown 代码围栏，不要解释。

JSON 结构必须如下：
{{
  "requirements": [
    {{"existing_id": "已有需求 id 或空字符串", "customer": "客户名或未明确", "summary": "客户需求", "change": "new|modified|cancelled|mentioned", "evidence": "原文引述", "start": "时间", "end": "时间"}}
  ],
  "action_items": [
    {{"owner": "负责人或未明确", "task": "事项", "due": "截止时间或未明确", "assigned_by": "交代人或未明确", "status": "open|done|unknown", "evidence": "原文引述", "start": "时间", "end": "时间"}}
  ],
  "decisions": [
    {{"summary": "已确定的决策", "evidence": "原文引述", "start": "时间", "end": "时间"}}
  ],
  "questions": [
    {{"summary": "待确认的问题", "evidence": "原文引述", "start": "时间", "end": "时间"}}
  ],
  "risks": [
    {{"summary": "风险", "evidence": "原文引述", "start": "时间", "end": "时间"}}
  ]
}}

规则：
- 只抽取在本次转写中明确出现的内容；不要凭常识补充。
- change 表示与“已有需求”的关系：new（新需求）、modified（修改）、cancelled（取消）、mentioned（再次提及但未变化）。
- 如果 change=modified，summary 必须写修改后的最新需求，不能照抄旧需求；如果 change=cancelled，summary 写被取消的需求。
- existing_id 只能从下面的“已有需求”列表中选择；无法确定就留空。
- 没有客户名称、负责人、截止时间或交代人时，写“未明确”。
- 找不到依据的内容不要放进结果。
- 输出合法 JSON，字符串中的引号需要正确转义。

已有需求：
{existing_json}

会议：{meeting.get('title', '')}
日期：{meeting.get('date', '')}
会议 ID：{meeting.get('id', '')}

转写：
{transcript}
"""
    return prompt, truncated


def _parse_json_object(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    try:
        data = json.loads(text)
    except Exception:
        data = json_repair.loads(text)
    if not isinstance(data, dict):
        raise ValueError("model did not return a JSON object")
    return data


def _norm_choice(value: Any, allowed: tuple[str, ...], default: str) -> str:
    text = str(value or "").strip().lower()
    return text if text in allowed else default


def _remove_prior_meeting_from_registry(registry: dict[str, Any], meeting_id: str) -> None:
    for req in registry.get("requirements") or []:
        history = req.get("history") or []
        req["history"] = [h for h in history if h.get("meeting_id") != meeting_id]
    kept = []
    for req in registry.get("requirements") or []:
        if req.get("history"):
            kept.append(req)
    registry["requirements"] = kept


@mcp.tool()
def meeting_extract_structured(meeting_id: str) -> str:
    """从会议转写抽取结构化需求、行动项、决策、问题和风险，并更新需求变更历史。"""
    meeting = _load(meeting_id)
    registry = _load_requirements_registry()
    _remove_prior_meeting_from_registry(registry, meeting_id)
    existing = [
        {
            "id": r.get("id"),
            "customer": r.get("customer", ""),
            "summary": r.get("summary", ""),
            "status": r.get("status", "open"),
        }
        for r in registry.get("requirements", [])
    ]
    prompt, truncated = _extraction_prompt(meeting, existing)
    try:
        data = _parse_json_object(_call_compiler(prompt))
    except Exception as exc:
        return json.dumps({"status": "error", "message": f"结构化抽取失败：{exc}"}, ensure_ascii=False)

    by_id = {r.get("id"): r for r in registry.get("requirements", [])}
    date = str(meeting.get("date") or "")
    reqs_out = []
    for raw in data.get("requirements") or []:
        if not isinstance(raw, dict):
            continue
        summary = str(raw.get("summary") or "").strip()
        if not summary:
            continue
        change = _norm_choice(raw.get("change"), ("new", "modified", "cancelled", "mentioned"), "new")
        existing_id = str(raw.get("existing_id") or "").strip()
        req = by_id.get(existing_id)
        if req is None:
            change = "new"
            req_id = f"req-{uuid.uuid4().hex[:8]}"
            req = {
                "id": req_id,
                "customer": str(raw.get("customer") or "未明确").strip(),
                "summary": summary,
                "status": "open",
                "first_seen": meeting_id,
                "last_seen": meeting_id,
                "history": [],
            }
            registry["requirements"].append(req)
            by_id[req_id] = req
        else:
            req_id = req.get("id")
            if change == "modified":
                req["summary"] = summary
            if change == "cancelled":
                req["status"] = "cancelled"
            elif change in ("new", "modified", "mentioned") and req.get("status") == "cancelled":
                req["status"] = "open"
            req["last_seen"] = meeting_id
            if raw.get("customer") and req.get("customer") in ("", "未明确"):
                req["customer"] = str(raw["customer"]).strip()
        req.setdefault("history", []).append(
            {
                "meeting_id": meeting_id,
                "date": date,
                "change": change,
                "summary": summary,
                "evidence": str(raw.get("evidence") or ""),
                "start": str(raw.get("start") or ""),
                "end": str(raw.get("end") or ""),
            }
        )
        reqs_out.append(
            {
                "id": req_id,
                "customer": req.get("customer", ""),
                "summary": summary,
                "change": change,
                "evidence": raw.get("evidence", ""),
                "start": raw.get("start", ""),
                "end": raw.get("end", ""),
            }
        )

    actions = []
    for raw in data.get("action_items") or []:
        if not isinstance(raw, dict):
            continue
        task = str(raw.get("task") or "").strip()
        if not task:
            continue
        actions.append(
            {
                "id": f"act-{uuid.uuid4().hex[:8]}",
                "owner": str(raw.get("owner") or "未明确").strip(),
                "task": task,
                "due": str(raw.get("due") or "未明确").strip(),
                "assigned_by": str(raw.get("assigned_by") or "未明确").strip(),
                "status": _norm_choice(raw.get("status"), ("open", "done", "unknown"), "open"),
                "evidence": str(raw.get("evidence") or ""),
                "start": str(raw.get("start") or ""),
                "end": str(raw.get("end") or ""),
            }
        )

    decisions = []
    for raw in data.get("decisions") or []:
        if isinstance(raw, dict) and str(raw.get("summary") or "").strip():
            decisions.append(
                {
                    "summary": str(raw["summary"]).strip(),
                    "evidence": str(raw.get("evidence") or ""),
                    "start": str(raw.get("start") or ""),
                    "end": str(raw.get("end") or ""),
                }
            )
    questions = []
    for raw in data.get("questions") or []:
        if isinstance(raw, dict) and str(raw.get("summary") or "").strip():
            questions.append(
                {
                    "summary": str(raw["summary"]).strip(),
                    "evidence": str(raw.get("evidence") or ""),
                    "start": str(raw.get("start") or ""),
                    "end": str(raw.get("end") or ""),
                }
            )
    risks = []
    for raw in data.get("risks") or []:
        if isinstance(raw, dict) and str(raw.get("summary") or "").strip():
            risks.append(
                {
                    "summary": str(raw["summary"]).strip(),
                    "evidence": str(raw.get("evidence") or ""),
                    "start": str(raw.get("start") or ""),
                    "end": str(raw.get("end") or ""),
                }
            )

    structured = {
        "meeting_id": meeting_id,
        "title": meeting.get("title", ""),
        "date": date,
        "extracted_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "transcript_truncated": truncated,
        "requirements": reqs_out,
        "action_items": actions,
        "decisions": decisions,
        "questions": questions,
        "risks": risks,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _structured_path(meeting_id).write_text(
        json.dumps(structured, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _save_requirements_registry(registry)
    return json.dumps(
        {
            "status": "success",
            "meeting_id": meeting_id,
            "transcript_truncated": truncated,
            "counts": {
                "requirements": len(reqs_out),
                "action_items": len(actions),
                "decisions": len(decisions),
                "questions": len(questions),
                "risks": len(risks),
            },
            "structured_path": str(_structured_path(meeting_id)),
        },
        ensure_ascii=False,
    )


@mcp.tool()
def meeting_get_structured(meeting_id: str) -> str:
    """读取一场会议已抽取的结构化信息；没有抽取过时返回提示。"""
    data = _load_structured(meeting_id)
    if not data:
        return json.dumps(
            {"status": "not_extracted", "message": "这场会议还没有结构化抽取，请先调用 meeting_extract_structured。"},
            ensure_ascii=False,
        )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def meeting_requirements(customer: str = "", query: str = "", include_closed: bool = False) -> str:
    """查看客户需求及其状态。可筛选客户名或关键词；默认排除已取消需求。"""
    registry = _load_requirements_registry()
    q = (query or "").lower()
    c = (customer or "").lower()
    rows = []
    for req in registry.get("requirements", []):
        if not include_closed and req.get("status") == "cancelled":
            continue
        haystack = " ".join(
            [str(req.get("customer", "")), str(req.get("summary", ""))]
            + [str(h.get("summary", "")) for h in req.get("history", [])]
        ).lower()
        if q and q not in haystack:
            continue
        if c and c not in str(req.get("customer", "")).lower():
            continue
        rows.append(req)
    rows.sort(key=lambda r: str(r.get("last_seen", "")), reverse=True)
    return json.dumps({"requirements": rows}, ensure_ascii=False)


@mcp.tool()
def meeting_requirement_changes(customer: str = "", query: str = "", limit: int = 20) -> str:
    """查看跨会议的需求变更历史（新增/修改/取消/再次提及），按会议倒序。"""
    registry = _load_requirements_registry()
    q = (query or "").lower()
    c = (customer or "").lower()
    events = []
    for req in registry.get("requirements", []):
        if c and c not in str(req.get("customer", "")).lower():
            continue
        for history in req.get("history", []):
            haystack = " ".join([str(req.get("summary", "")), str(history.get("summary", ""))]).lower()
            if q and q not in haystack:
                continue
            events.append(
                {
                    "requirement_id": req.get("id"),
                    "customer": req.get("customer", ""),
                    "current_summary": req.get("summary", ""),
                    "status": req.get("status", "open"),
                    "meeting_id": history.get("meeting_id"),
                    "date": history.get("date"),
                    "change": history.get("change"),
                    "summary": history.get("summary"),
                    "evidence": history.get("evidence"),
                    "start": history.get("start"),
                    "end": history.get("end"),
                }
            )
    events.sort(key=lambda e: (str(e.get("date") or ""), str(e.get("meeting_id") or "")), reverse=True)
    return json.dumps({"changes": events[: max(1, int(limit))]}, ensure_ascii=False)


@mcp.tool()
def meeting_tasks(owner: str = "", assigned_by: str = "", query: str = "", status: str = "", limit: int = 50) -> str:
    """跨会议查看行动项。可按负责人、交代人、关键词筛选；返回会议与引用。"""
    q = (query or "").lower()
    own = (owner or "").lower()
    by = (assigned_by or "").lower()
    st = (status or "").lower()
    rows = []
    for path in _files():
        meeting_id = path.stem
        structured = _load_structured(meeting_id)
        if not structured:
            continue
        for action in structured.get("action_items", []):
            if own and own not in str(action.get("owner", "")).lower():
                continue
            if by and by not in str(action.get("assigned_by", "")).lower():
                continue
            if st and st != str(action.get("status", "")).lower():
                continue
            haystack = " ".join([str(action.get("task", "")), str(action.get("owner", "")), str(action.get("assigned_by", ""))]).lower()
            if q and q not in haystack:
                continue
            rows.append(
                {
                    **action,
                    "meeting_id": meeting_id,
                    "meeting_title": structured.get("title", ""),
                    "date": structured.get("date", ""),
                }
            )
    rows.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("meeting_id") or "")), reverse=True)
    return json.dumps({"tasks": rows[: max(1, int(limit))]}, ensure_ascii=False)


@mcp.tool()
def meeting_decisions(query: str = "", limit: int = 50) -> str:
    """跨会议查看已确定的决策，可按关键词筛选。"""
    q = (query or "").lower()
    rows = []
    for path in _files():
        meeting_id = path.stem
        structured = _load_structured(meeting_id)
        if not structured:
            continue
        for decision in structured.get("decisions", []):
            haystack = str(decision.get("summary", "")).lower()
            if q and q not in haystack:
                continue
            rows.append(
                {
                    **decision,
                    "meeting_id": meeting_id,
                    "meeting_title": structured.get("title", ""),
                    "date": structured.get("date", ""),
                }
            )
    rows.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("meeting_id") or "")), reverse=True)
    return json.dumps({"decisions": rows[: max(1, int(limit))]}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
