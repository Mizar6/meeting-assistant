"""Seed the meeting store with realistic demo meetings adapted from public
meeting-minutes / transcript samples.

Sources used for the adapted scenarios:
- https://github.com/asgard-ai-platform/skills/blob/main/ops-meeting-minutes/examples/sample_scenario.md
- https://github.com/tommy-ca/notion-skills/blob/main/plugins/notion-skills/skills/knowledge-capture/examples/example-meeting-summary.md
- https://github.com/coleam00/ottomator-agents/blob/main/docling-rag-agent/docling_basics/output/output_meeting-notes-2025-01-08.md

The names, dates, metrics, and wording are localized and shortened for this app;
they are demonstration data, not a verbatim import.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("MEETING_DATA_DIR", str(Path.home() / "cow" / "meetings"))
import server as meeting_tools  # noqa: E402

DATA_DIR = Path(os.environ["MEETING_DATA_DIR"])


def _stats_table(meeting: dict) -> str:
    result = meeting_tools._speaker_stats(meeting)
    if not result.get("available"):
        return "暂无可用发言统计。"
    rows = ["| 参会人 | 说话次数 | 发言时长 | 占比 |", "|---|---:|---:|---:|"]
    for person in result.get("stats", []):
        rows.append(
            f"| {person['name']} | {person['speaking_count']} | {person['duration']} | {person['ratio'] * 100:.2f}% |"
        )
    return "\n".join(rows)


def _write_meeting(meeting: dict, structured: dict, minutes_template: str) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    meeting_id = meeting["id"]
    minutes = minutes_template.replace("{{STATS}}", _stats_table(meeting)).replace("{{TITLE}}", meeting["title"])
    (DATA_DIR / f"{meeting_id}.json").write_text(
        json.dumps(meeting, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / f"{meeting_id}.minutes.md").write_text(minutes, encoding="utf-8")
    (DATA_DIR / f"{meeting_id}.structured.json").write_text(
        json.dumps(structured, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _segment(speaker: str, start: int, end: int, text: str) -> dict:
    return {"speaker": speaker, "start": start, "end": end, "text": text}


# ---------------------------------------------------------------------------
# 1. Q2 roadmap review (adapted from the public roadmap sample)
# ---------------------------------------------------------------------------
roadmap = {
    "id": "seed-2026-12-08-roadmap",
    "title": "Q2 产品路线图评审",
    "date": "2026-12-08",
    "source": "public-sample",
    "participants": [
        {"name": "陈岚", "role": "产品负责人", "speaker": "说话人1"},
        {"name": "叶明", "role": "研发负责人", "speaker": "说话人2"},
        {"name": "倪静", "role": "设计", "speaker": "说话人3"},
        {"name": "唐凯", "role": "销售", "speaker": "说话人4"},
        {"name": "刘威", "role": "CEO", "speaker": "说话人5"},
    ],
    "segments": [
        _segment("说话人1", 0, 20, "今天过 Q2 优先级，三个议题：移动端、新用户引导、CSV 导出问题。"),
        _segment("说话人4", 20, 45, "头部企业客户 Kroll、Hartmann 等五家，续约前都问移动端，已经算阻断项。"),
        _segment("说话人2", 45, 80, "最小可行版本至少 3 个月；如果 6 月上线，现在就要开工，还要砍掉其他路线图项。"),
        _segment("说话人5", 80, 105, "我希望 6 月可以用上，旗舰客户峰会要演示。"),
        _segment("说话人1", 105, 145, "6 月这个时间和研发评估冲突，今天先不拍；叶明和刘威单独对齐，最晚 12 月 11 日。"),
        _segment("说话人3", 145, 180, "新引导流程 mockup 这版反馈不错，但今天时间不够，建议下次给 5 分钟明确建议。"),
        _segment("说话人1", 180, 205, "可以，下周跟进会决策；倪静准备 go/no-go。"),
        _segment("说话人4", 205, 230, "CSV 导出 bug 客户投诉很多，具体数量没统计。"),
        _segment("说话人1", 230, 265, "先按 P1，修复前不做新功能；负责人今天下班前由我指派。"),
        _segment("说话人1", 265, 310, "行动项：唐凯访谈 Top 5 企业客户，12 月 14 日给一页纸；叶明拆研发范围，12 月 14 日；我安排刘威和叶明对齐，12 月 11 日。"),
        _segment("说话人5", 310, 325, "可以，峰会演示是硬需求。"),
        _segment("说话人1", 325, 350, "下次会 12 月 15 日，先过移动端和引导决策。"),
    ],
}

roadmap_structured = {
    "meeting_id": "seed-2026-12-08-roadmap",
    "title": "Q2 产品路线图评审",
    "date": "2026-12-08",
    "extracted_at": "2026-12-08T10:30:00",
    "transcript_truncated": False,
    "requirements": [
        {"id": "req-mobile-access", "customer": "企业客户", "summary": "支持移动端访问", "change": "new",
         "evidence": "唐凯：头部企业客户 Kroll、Hartmann 等五家，续约前都问移动端，已经算阻断项。", "start": "00:20", "end": "00:45"},
        {"id": "req-onboarding-redesign", "customer": "未明确", "summary": "新用户引导流程改版", "change": "new",
         "evidence": "倪静：新引导流程 mockup 这版反馈不错，建议下次给 5 分钟明确建议。", "start": "02:25", "end": "03:00"},
        {"id": "req-csv-export-fix", "customer": "企业客户", "summary": "修复 CSV 导出错误", "change": "new",
         "evidence": "唐凯：CSV 导出 bug 客户投诉很多。", "start": "03:25", "end": "03:50"},
    ],
    "action_items": [
        {"id": "act-roadmap-1", "owner": "唐凯", "task": "访谈 Top 5 企业客户，输出一页纸结论", "due": "2026-12-14", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：唐凯访谈 Top 5 企业客户，12 月 14 日给一页纸。", "start": "04:25", "end": "05:10"},
        {"id": "act-roadmap-2", "owner": "叶明", "task": "拆移动端研发范围（MVP 与完整版）", "due": "2026-12-14", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：叶明拆研发范围，12 月 14 日。", "start": "04:25", "end": "05:10"},
        {"id": "act-roadmap-3", "owner": "陈岚", "task": "安排刘威与叶明对齐移动端时间线", "due": "2026-12-11", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：我安排刘威和叶明对齐，12 月 11 日。", "start": "01:45", "end": "02:25"},
        {"id": "act-roadmap-4", "owner": "陈岚", "task": "给 CSV 导出 bug 指派负责人", "due": "2026-12-08", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：负责人今天下班前由我指派。", "start": "03:50", "end": "04:25"},
        {"id": "act-roadmap-5", "owner": "倪静", "task": "准备引导改版 go/no-go 的 5 分钟建议", "due": "2026-12-15", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：倪静准备 go/no-go。", "start": "03:00", "end": "03:25"},
    ],
    "decisions": [
        {"summary": "CSV 导出 bug 列为 P1，修复前不排新功能", "evidence": "陈岚：先按 P1，修复前不做新功能。", "start": "03:50", "end": "04:25"},
        {"summary": "移动端 6 月上线时间没有当场拍板，转入会外对齐", "evidence": "陈岚：6 月这个时间和研发评估冲突，今天先不拍。", "start": "01:45", "end": "02:25"},
        {"summary": "新用户引导改版推迟到 12 月 15 日跟进会决策", "evidence": "陈岚：下周跟进会决策。", "start": "03:00", "end": "03:25"},
    ],
    "questions": [
        {"summary": "移动端是否能在 6 月峰会前交付？", "evidence": "刘威：我希望 6 月可以用上。", "start": "01:20", "end": "01:45"},
    ],
    "risks": [
        {"summary": "6 月峰会演示依赖移动端，而研发估算至少 3 个月", "evidence": "叶明：最小可行版本至少 3 个月。", "start": "00:45", "end": "01:20"},
    ],
}

roadmap_minutes = """# {{TITLE}}

**会议 ID**：seed-2026-12-08-roadmap  
**日期**：2026-12-08  
**参会人**：陈岚（产品负责人）、叶明（研发负责人）、倪静（设计）、唐凯（销售）、刘威（CEO）

## 参会人与发言统计

{{STATS}}

## 议程

1. 移动端：可行性与时间线
2. 新用户引导改版：go/no-go
3. CSV 导出 bug：优先级与负责人

## 议题与结论

### 议题 1：移动端时间线

**讨论摘要**  
唐凯反馈 Kroll、Hartmann 等五家头部企业客户在续约前都提出移动端需求，已是续约阻断项。叶明评估最小可行版本至少需要 3 个月；刘威希望 6 月旗舰客户峰会能用上。

**结论**  
把移动端列为 Q2 高优候选，但 6 月上线时间未在本次会议拍板。

**分歧**  
CEO 希望在 6 月峰会演示；研发认为 6 月交付需要立即开工并砍掉其他路线图项。

**已确定的决策**  
- 时间线转入会外对齐，最晚 12 月 11 日完成。
- 唐凯负责访谈 Top 5 企业客户，叶明负责拆分 MVP 与完整版范围。

**未定事项**  
- 6 月上线是否可行。
- 为移动端让路的其他路线图项。

### 议题 2：新用户引导改版

**讨论摘要**  
倪静展示了新的 onboarding mockup，初步反馈积极；会议时间不足，没有完成 go/no-go。

**结论**  
推迟到 12 月 15 日跟进会，由倪静给出 5 分钟明确建议。

**分歧**  
无明确分歧。

**已确定的决策**  
- 引导改版进入下次会议决策。

**未定事项**  
- 是否采用当前 mockup 进入开发。

### 议题 3：CSV 导出 bug

**讨论摘要**  
唐凯报告客户投诉多，但会议中没有给出具体投诉数量，也没有当场指定负责人。

**结论**  
列为 P1，修复前不启动新的功能项。

**分歧**  
无明确分歧。

**已确定的决策**  
- CSV 导出 bug 优先级为 P1。
- 修复前不排新功能。

**未定事项**  
- bug 负责人。
- 具体投诉数量与影响范围。

## 已确定的决策

1. CSV 导出 bug 列为 P1，修复前不排新功能。
2. 移动端 6 月上线时间转入会外对齐。
3. 新用户引导改版推迟到 12 月 15 日决策。

## 行动项

| 负责人 | 任务 | 截止时间 | 交代人 | 原文引用 |
|---|---|---|---|---|
| 唐凯 | 访谈 Top 5 企业客户，输出一页纸结论 | 2026-12-14 | 陈岚 | [04:25-05:10] |
| 叶明 | 拆移动端研发范围（MVP 与完整版） | 2026-12-14 | 陈岚 | [04:25-05:10] |
| 陈岚 | 安排刘威与叶明对齐移动端时间线 | 2026-12-11 | 陈岚 | [01:45-02:25] |
| 陈岚 | 给 CSV 导出 bug 指派负责人 | 2026-12-08 | 陈岚 | [03:50-04:25] |
| 倪静 | 准备引导改版 go/no-go 的 5 分钟建议 | 2026-12-15 | 陈岚 | [03:00-03:25] |

## 未定事项与风险

- 移动端 6 月交付可行性未定，峰会演示依赖该项目。
- CSV 导出 bug 暂无负责人。
- 引导改版 go/no-go 未决策。

## 下次会议

- 2026-12-15，先过移动端时间线、引导改版决策和行动项回顾。
"""

# ---------------------------------------------------------------------------
# 2. Roadmap follow-up (the next meeting requested in the sample)
# ---------------------------------------------------------------------------
followup = {
    "id": "seed-2026-12-15-roadmap-followup",
    "title": "Q2 路线图跟进会",
    "date": "2026-12-15",
    "source": "public-sample",
    "participants": [
        {"name": "陈岚", "role": "产品负责人", "speaker": "说话人1"},
        {"name": "叶明", "role": "研发负责人", "speaker": "说话人2"},
        {"name": "倪静", "role": "设计", "speaker": "说话人3"},
        {"name": "刘威", "role": "CEO", "speaker": "说话人4"},
    ],
    "segments": [
        _segment("说话人1", 0, 20, "今天先解决移动端和引导改版，最后更新 CSV 修复和行动项。"),
        _segment("说话人2", 20, 70, "和 CEO 对齐后，移动端拆成两个阶段：第一阶段 Web/PWA 快捷访问 6 周；原生 App 3 个月。建议先做 PWA，6 月峰会能演示。"),
        _segment("说话人4", 70, 95, "同意先 PWA，峰会演示用 PWA；原生 App 放到 Q3。"),
        _segment("说话人3", 95, 135, "引导改版建议先上线 A 版本，核心是减少第一步字段；我会在 12 月 18 日给可开发稿。"),
        _segment("说话人1", 135, 180, "决策：PWA 先行，原生放 Q3；引导改版 A 版本进入开发；CSV 修复已合并，12 月 14 日解决。"),
        _segment("说话人2", 180, 215, "PWA 需要 2 名前端，会从报表项目借人，报表项目顺延一周。"),
        _segment("说话人1", 215, 260, "行动项：叶明 12 月 18 日给 PWA 技术方案；倪静 12 月 18 日给设计稿；唐凯 12 月 17 日反馈客户访谈结果。"),
    ],
}

followup_structured = {
    "meeting_id": "seed-2026-12-15-roadmap-followup",
    "title": "Q2 路线图跟进会",
    "date": "2026-12-15",
    "extracted_at": "2026-12-15T15:10:00",
    "transcript_truncated": False,
    "requirements": [
        {"id": "req-mobile-access", "customer": "企业客户", "summary": "移动端访问：先上线 PWA，原生 App 延至 Q3", "change": "modified",
         "evidence": "陈岚：决策：PWA 先行，原生放 Q3。", "start": "02:15", "end": "03:00"},
        {"id": "req-onboarding-redesign", "customer": "未明确", "summary": "新用户引导流程改版，先上线 A 版本", "change": "modified",
         "evidence": "陈岚：引导改版 A 版本进入开发。", "start": "02:15", "end": "03:00"},
        {"id": "req-csv-export-fix", "customer": "企业客户", "summary": "CSV 导出错误已修复", "change": "modified",
         "evidence": "陈岚：CSV 修复已合并，12 月 14 日解决。", "start": "02:15", "end": "03:00"},
    ],
    "action_items": [
        {"id": "act-followup-1", "owner": "叶明", "task": "输出 PWA 技术方案", "due": "2026-12-18", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：叶明 12 月 18 日给 PWA 技术方案。", "start": "03:35", "end": "04:20"},
        {"id": "act-followup-2", "owner": "倪静", "task": "输出引导改版 A 版本设计稿", "due": "2026-12-18", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：倪静 12 月 18 日给设计稿。", "start": "03:35", "end": "04:20"},
        {"id": "act-followup-3", "owner": "唐凯", "task": "反馈 Top 5 企业客户访谈结果", "due": "2026-12-17", "assigned_by": "陈岚", "status": "open",
         "evidence": "陈岚：唐凯 12 月 17 日反馈客户访谈结果。", "start": "03:35", "end": "04:20"},
    ],
    "decisions": [
        {"summary": "移动端改为 PWA 先行，原生 App 延至 Q3", "evidence": "陈岚：PWA 先行，原生放 Q3。", "start": "02:15", "end": "03:00"},
        {"summary": "引导改版 A 版本进入开发", "evidence": "陈岚：引导改版 A 版本进入开发。", "start": "02:15", "end": "03:00"},
        {"summary": "CSV 导出错误已于 12 月 14 日解决", "evidence": "陈岚：CSV 修复已合并，12 月 14 日解决。", "start": "02:15", "end": "03:00"},
    ],
    "questions": [],
    "risks": [
        {"summary": "PWA 需要从报表项目借 2 名前端，报表项目顺延一周", "evidence": "叶明：会从报表项目借人，报表项目顺延一周。", "start": "03:00", "end": "03:35"},
    ],
}

followup_minutes = """# {{TITLE}}

**会议 ID**：seed-2026-12-15-roadmap-followup  
**日期**：2026-12-15  
**参会人**：陈岚（产品负责人）、叶明（研发负责人）、倪静（设计）、刘威（CEO）

## 参会人与发言统计

{{STATS}}

## 议程

1. 移动端：PWA 与原生 App 的阶段选择
2. 新用户引导改版：go/no-go
3. CSV 导出修复与行动项更新

## 议题与结论

### 议题 1：移动端

**讨论摘要**  
叶明与 CEO 已完成会外对齐。移动端拆成 Web/PWA 与原生 App 两个阶段；PWA 预计 6 周，原生 App 需要 3 个月。刘威同意峰会先用 PWA 演示。

**结论**  
PWA 先行，原生 App 放到 Q3。

**分歧**  
无明确分歧。

**已确定的决策**  
- 移动端第一阶段做 PWA，6 月峰会演示。
- 原生 App 放到 Q3。
- PWA 需要从报表项目借 2 名前端，报表项目顺延一周。

**未定事项**  
- PWA 的具体技术方案，叶明 12 月 18 日输出。

### 议题 2：新用户引导改版

**讨论摘要**  
倪静建议先上线 A 版本，核心是减少第一步字段；设计稿 12 月 18 日可交付。

**结论**  
A 版本进入开发。

**分歧**  
无明确分歧。

**已确定的决策**  
- 引导改版 A 版本进入开发。

**未定事项**  
- 开发排期与上线时间。

### 议题 3：CSV 导出修复

**讨论摘要**  
陈岚更新 CSV 修复已于 12 月 14 日合并解决。

**结论**  
CSV 导出 bug 已在 12 月 14 日解决。

**分歧**  
无明确分歧。

**已确定的决策**  
- CSV 修复完成。

**未定事项**  
无。

## 已确定的决策

1. PWA 先行，原生 App 放到 Q3。
2. 引导改版 A 版本进入开发。
3. CSV 导出错误已修复。

## 行动项

| 负责人 | 任务 | 截止时间 | 交代人 | 原文引用 |
|---|---|---|---|---|
| 叶明 | 输出 PWA 技术方案 | 2026-12-18 | 陈岚 | [03:35-04:20] |
| 倪静 | 输出引导改版 A 版本设计稿 | 2026-12-18 | 陈岚 | [03:35-04:20] |
| 唐凯 | 反馈 Top 5 企业客户访谈结果 | 2026-12-17 | 陈岚 | [03:35-04:20] |

## 未定事项与风险

- PWA 技术方案与前端资源借调尚未落细。
- 报表项目因借人顺延一周。

## 下次会议

- 2026-12-22，回顾 PWA 技术方案、设计稿和客户访谈结果。
"""

# ---------------------------------------------------------------------------
# 3. Passwordless authentication strategy (adapted from the public sample)
# ---------------------------------------------------------------------------
auth = {
    "id": "seed-2026-11-25-auth",
    "title": "登录体验升级评审",
    "date": "2026-11-25",
    "source": "public-sample",
    "participants": [
        {"name": "林晓", "role": "产品", "speaker": "说话人1"},
        {"name": "周哲", "role": "设计", "speaker": "说话人2"},
        {"name": "陈默", "role": "研发负责人", "speaker": "说话人3"},
        {"name": "赵琪", "role": "基础设施", "speaker": "说话人4"},
    ],
    "segments": [
        _segment("说话人1", 0, 25, "今天讨论登录体验升级，目标是用 passkey 替代密码，但要兼容老系统。"),
        _segment("说话人3", 25, 65, "老系统还有客户在用，不能一步切换，建议分阶段。"),
        _segment("说话人2", 65, 105, "新流程设计已经出了，Web 端先做，移动端随后；旧系统最终要迁移。"),
        _segment("说话人1", 105, 160, "决策：Phase 1 Web passkey，Phase 2 移动端，Phase 3 老系统迁移；林晓写规格，周哲负责各阶段设计，陈默协调工程。"),
        _segment("说话人4", 160, 200, "部署方案和现有用户迁移计划要单独讨论，基础设施下周给方案。"),
        _segment("说话人3", 200, 230, "当前认证性能问题不是阻塞项，新架构会顺带解决。"),
        _segment("说话人1", 230, 280, "行动项：林晓 12 月 2 日给规格；周哲 12 月 5 日给设计；陈默 12 月 8 日给迁移计划；赵琪 12 月 8 日给部署方案。"),
    ],
}

auth_structured = {
    "meeting_id": "seed-2026-11-25-auth",
    "title": "登录体验升级评审",
    "date": "2026-11-25",
    "extracted_at": "2026-11-25T16:00:00",
    "transcript_truncated": False,
    "requirements": [
        {"id": "req-passkeys", "customer": "未明确", "summary": "支持 Passkey 无密码登录（分阶段）", "change": "new",
         "evidence": "林晓：目标是用 passkey 替代密码。", "start": "00:00", "end": "00:25"},
        {"id": "req-legacy-auth-compat", "customer": "老系统客户", "summary": "兼容旧系统登录方式并提供迁移路径", "change": "new",
         "evidence": "陈默：老系统还有客户在用，不能一步切换，建议分阶段。", "start": "00:25", "end": "01:05"},
    ],
    "action_items": [
        {"id": "act-auth-1", "owner": "林晓", "task": "输出 passkey 规格与分阶段要求", "due": "2026-12-02", "assigned_by": "林晓", "status": "open",
         "evidence": "林晓：林晓 12 月 2 日给规格。", "start": "03:50", "end": "04:40"},
        {"id": "act-auth-2", "owner": "周哲", "task": "输出各阶段登录流程设计稿", "due": "2026-12-05", "assigned_by": "林晓", "status": "open",
         "evidence": "林晓：周哲 12 月 5 日给设计。", "start": "03:50", "end": "04:40"},
        {"id": "act-auth-3", "owner": "陈默", "task": "输出现有用户迁移计划", "due": "2026-12-08", "assigned_by": "林晓", "status": "open",
         "evidence": "林晓：陈默 12 月 8 日给迁移计划。", "start": "03:50", "end": "04:40"},
        {"id": "act-auth-4", "owner": "赵琪", "task": "输出部署方案", "due": "2026-12-08", "assigned_by": "林晓", "status": "open",
         "evidence": "林晓：赵琪 12 月 8 日给部署方案。", "start": "03:50", "end": "04:40"},
    ],
    "decisions": [
        {"summary": "采用分阶段 passkey 方案：Web、移动端、旧系统迁移", "evidence": "林晓：Phase 1 Web passkey，Phase 2 移动端，Phase 3 老系统迁移。", "start": "01:45", "end": "02:40"},
        {"summary": "认证性能问题列为观察项，不阻塞当前方案", "evidence": "陈默：当前认证性能问题不是阻塞项，新架构会顺带解决。", "start": "03:20", "end": "03:50"},
    ],
    "questions": [
        {"summary": "旧系统迁移的截止时间是什么？", "evidence": "林晓：旧系统最终要迁移。", "start": "01:05", "end": "01:45"},
    ],
    "risks": [
        {"summary": "旧系统兼容性可能拖长整体迁移周期", "evidence": "陈默：老系统还有客户在用，不能一步切换。", "start": "00:25", "end": "01:05"},
    ],
}

auth_minutes = """# {{TITLE}}

**会议 ID**：seed-2026-11-25-auth  
**日期**：2026-11-25  
**参会人**：林晓（产品）、周哲（设计）、陈默（研发负责人）、赵琪（基础设施）

## 参会人与发言统计

{{STATS}}

## 议程

1. 登录体验升级：passkey 替代密码
2. 旧系统兼容与迁移路径
3. 部署、迁移与行动项

## 议题与结论

### 议题 1：Passkey 登录

**讨论摘要**  
林晓提出用 passkey 替代密码，目标覆盖 Web 与移动端；陈默指出老系统客户仍在用密码，不能一步切换。

**结论**  
采用分阶段 rollout，先 Web，再移动端，最后老系统迁移。

**分歧**  
无明确分歧。

**已确定的决策**  
- Phase 1：Web 端 passkey。
- Phase 2：移动端 passkey。
- Phase 3：旧系统兼容与迁移。

**未定事项**  
- 旧系统迁移截止时间。

### 议题 2：旧系统兼容与迁移

**讨论摘要**  
陈默强调旧系统仍需保留密码登录；赵琪提出部署方案和现有用户迁移计划需要单独讨论。

**结论**  
兼容能力与迁移路径纳入 Phase 3，迁移计划会外补齐。

**分歧**  
无明确分歧。

**已确定的决策**  
- 旧系统在迁移完成前保留密码登录。
- 迁移计划由陈默在 12 月 8 日输出。

**未定事项**  
- 迁移完成日期。

### 议题 3：部署与性能

**讨论摘要**  
赵琪负责部署方案；陈默认为当前认证性能问题不是阻塞项，新架构会顺带解决。

**结论**  
性能问题进入观察列表；部署方案 12 月 8 日输出。

**分歧**  
无明确分歧。

**已确定的决策**  
- 认证性能问题不阻塞当前方案。

**未定事项**  
- 新架构上线后的性能验证指标。

## 已确定的决策

1. Passkey 分阶段上线：Web → 移动端 → 旧系统。
2. 旧系统迁移前保留密码登录。
3. 认证性能问题列为观察项。

## 行动项

| 负责人 | 任务 | 截止时间 | 交代人 | 原文引用 |
|---|---|---|---|---|
| 林晓 | 输出 passkey 规格与分阶段要求 | 2026-12-02 | 林晓 | [03:50-04:40] |
| 周哲 | 输出各阶段登录流程设计稿 | 2026-12-05 | 林晓 | [03:50-04:40] |
| 陈默 | 输出现有用户迁移计划 | 2026-12-08 | 林晓 | [03:50-04:40] |
| 赵琪 | 输出部署方案 | 2026-12-08 | 林晓 | [03:50-04:40] |

## 未定事项与风险

- 旧系统迁移完成日期未定。
- 旧系统兼容性可能拖长整体迁移周期。
- 新架构上线后的性能验证指标未定。

## 下次会议

- 2026-12-02，评审 passkey 规格和设计方向。
"""

# ---------------------------------------------------------------------------
# 4. Product strategy review (adapted from the public DocFlow sample)
# ---------------------------------------------------------------------------
strategy = {
    "id": "seed-2026-12-10-strategy",
    "title": "Q4 产品战略与路线图评审",
    "date": "2026-12-10",
    "source": "public-sample",
    "participants": [
        {"name": "苏敏", "role": "CTO", "speaker": "说话人1"},
        {"name": "韩磊", "role": "产品副总裁", "speaker": "说话人2"},
        {"name": "陈岚", "role": "产品经理", "speaker": "说话人3"},
        {"name": "唐凯", "role": "销售负责人", "speaker": "说话人4"},
        {"name": "赵琪", "role": "客户成功", "speaker": "说话人5"},
    ],
    "segments": [
        _segment("说话人1", 0, 25, "今天对齐 Q4 产品优先级，过客户反馈和 ConversePro 发布时间。"),
        _segment("说话人3", 25, 70, "文档流 AI 第四季度活跃客户 47，超目标 57%；NPS 73，客户续约意愿明显提升。"),
        _segment("说话人5", 70, 110, "批量处理 API 是现有客户扩量的第一阻塞，高用量客户触达限流。"),
        _segment("说话人2", 110, 150, "同意把批量 API 列为 Q1 高优；自定义字段模板也高优。"),
        _segment("说话人4", 150, 190, "多语言、手写识别需求在上升，但先不做；Webhook 集成可以排在批量 API 之后。"),
        _segment("说话人1", 190, 240, "决策：Q1 先做批量 API 和自定义字段，Webhook 第二季度；多语言和手写识别进入观察列表。"),
        _segment("说话人3", 240, 285, "行动项：韩磊 12 月 17 日给 Q1 范围；陈岚 12 月 17 日整理客户反馈清单；唐凯 12 月 17 日确认前五客户；赵琪 12 月 16 日给限流案例。"),
        _segment("说话人1", 285, 310, "下次评审 1 月 8 日。"),
    ],
}

strategy_structured = {
    "meeting_id": "seed-2026-12-10-strategy",
    "title": "Q4 产品战略与路线图评审",
    "date": "2026-12-10",
    "extracted_at": "2026-12-10T17:00:00",
    "transcript_truncated": False,
    "requirements": [
        {"id": "req-batch-api", "customer": "企业客户", "summary": "批量处理 API", "change": "new",
         "evidence": "赵琪：批量处理 API 是现有客户扩量的第一阻塞。", "start": "01:10", "end": "01:50"},
        {"id": "req-custom-fields", "customer": "全部客户", "summary": "自定义字段抽取模板", "change": "new",
         "evidence": "韩磊：自定义字段模板也高优。", "start": "01:50", "end": "02:30"},
        {"id": "req-webhooks", "customer": "技术型客户", "summary": "Webhook 集成", "change": "new",
         "evidence": "唐凯：Webhook 集成可以排在批量 API 之后。", "start": "02:30", "end": "03:10"},
    ],
    "action_items": [
        {"id": "act-strategy-1", "owner": "韩磊", "task": "给出 Q1 批量 API 与自定义字段的范围", "due": "2026-12-17", "assigned_by": "苏敏", "status": "open",
         "evidence": "苏敏：韩磊 12 月 17 日给 Q1 范围。", "start": "04:00", "end": "04:45"},
        {"id": "act-strategy-2", "owner": "陈岚", "task": "整理 Q4 客户反馈清单", "due": "2026-12-17", "assigned_by": "苏敏", "status": "open",
         "evidence": "苏敏：陈岚 12 月 17 日整理客户反馈清单。", "start": "04:00", "end": "04:45"},
        {"id": "act-strategy-3", "owner": "唐凯", "task": "确认前五客户的续约与功能需求", "due": "2026-12-17", "assigned_by": "苏敏", "status": "open",
         "evidence": "苏敏：唐凯 12 月 17 日确认前五客户。", "start": "04:00", "end": "04:45"},
        {"id": "act-strategy-4", "owner": "赵琪", "task": "给出高用量客户触达限流的案例", "due": "2026-12-16", "assigned_by": "苏敏", "status": "open",
         "evidence": "苏敏：赵琪 12 月 16 日给限流案例。", "start": "04:00", "end": "04:45"},
    ],
    "decisions": [
        {"summary": "Q1 优先做批量处理 API 与自定义字段模板", "evidence": "苏敏：Q1 先做批量 API 和自定义字段。", "start": "03:10", "end": "04:00"},
        {"summary": "Webhook 集成为 Q2 优先级；多语言和手写识别进入观察列表", "evidence": "苏敏：Webhook 第二季度；多语言和手写识别进入观察列表。", "start": "03:10", "end": "04:00"},
    ],
    "questions": [
        {"summary": "多语言和手写识别何时进入路线图？", "evidence": "唐凯：多语言、手写识别需求在上升，但先不做。", "start": "02:30", "end": "03:10"},
    ],
    "risks": [
        {"summary": "批量 API 的限流改造可能影响现有高用量客户", "evidence": "赵琪：高用量客户触达限流。", "start": "01:10", "end": "01:50"},
    ],
}

strategy_minutes = """# {{TITLE}}

**会议 ID**：seed-2026-12-10-strategy  
**日期**：2026-12-10  
**参会人**：苏敏（CTO）、韩磊（产品副总裁）、陈岚（产品经理）、唐凯（销售负责人）、赵琪（客户成功）

## 参会人与发言统计

{{STATS}}

## 议程

1. Q4 产品表现与客户反馈
2. Q1 产品优先级
3. Webhook、多语言、手写识别的排序

## 议题与结论

### 议题 1：客户反馈与产品表现

**讨论摘要**  
陈岚报告文档流 AI 第四季度活跃客户 47、NPS 73，明显超过目标。赵琪指出批量处理 API 是高用量客户扩量的第一阻塞，已有客户触达限流。

**结论**  
批量 API 进入 Q1 高优；客户限流案例需要补充量化。

**分歧**  
无明确分歧。

**已确定的决策**  
- 批量 API 为 Q1 第一优先。

**未定事项**  
- 限流影响的具体客户数与流失风险。

### 议题 2：Q1 路线图

**讨论摘要**  
韩磊同意批量 API 与自定义字段模板一起列为 Q1 高优；唐凯提出 Webhook、多语言和手写识别需求在上升，但希望先聚焦核心功能。

**结论**  
Q1 做批量 API 和自定义字段；Webhook 排到 Q2；多语言和手写识别进入观察列表。

**分歧**  
销售希望更快覆盖多语言和手写识别；产品与 CEO 认为 Q1 资源应集中在核心 API。

**已确定的决策**  
- Q1：批量处理 API、自定义字段模板。
- Q2：Webhook 集成。
- 观察列表：多语言、手写识别。

**未定事项**  
- 多语言和手写识别的进入时间。

### 议题 3：行动项

**讨论摘要**  
苏敏分配 Q1 范围、客户反馈清单、前五客户确认、限流案例四项行动。

**结论**  
各项行动在 2026-12-16 至 2026-12-17 完成。

**分歧**  
无明确分歧。

**已确定的决策**  
- Q1 范围由韩磊 12 月 17 日输出。

**未定事项**  
- 下次评审时间已定为 2027-01-08。

## 已确定的决策

1. Q1 优先做批量处理 API 与自定义字段模板。
2. Webhook 集成为 Q2 优先级。
3. 多语言和手写识别进入观察列表。

## 行动项

| 负责人 | 任务 | 截止时间 | 交代人 | 原文引用 |
|---|---|---|---|---|
| 韩磊 | 给出 Q1 批量 API 与自定义字段的范围 | 2026-12-17 | 苏敏 | [04:00-04:45] |
| 陈岚 | 整理 Q4 客户反馈清单 | 2026-12-17 | 苏敏 | [04:00-04:45] |
| 唐凯 | 确认前五客户的续约与功能需求 | 2026-12-17 | 苏敏 | [04:00-04:45] |
| 赵琪 | 给出高用量客户触达限流的案例 | 2026-12-16 | 苏敏 | [04:00-04:45] |

## 未定事项与风险

- 限流改造对现有高用量客户的影响。
- 多语言和手写识别的进入时间。
- 批量 API 的客户侧接入计划。

## 下次会议

- 2027-01-08，评审 Q1 范围与客户反馈。
"""

# ---------------------------------------------------------------------------
# Requirement registry entries (cross-meeting history)
# ---------------------------------------------------------------------------
REQUIREMENTS = [
    {
        "id": "req-mobile-access", "customer": "企业客户",
        "summary": "移动端访问：先上线 PWA，原生 App 延至 Q3", "status": "open",
        "first_seen": "seed-2026-12-08-roadmap", "last_seen": "seed-2026-12-15-roadmap-followup",
        "history": [
            {"meeting_id": "seed-2026-12-08-roadmap", "date": "2026-12-08", "change": "new",
             "summary": "支持移动端访问",
             "evidence": "唐凯：头部企业客户 Kroll、Hartmann 等五家，续约前都问移动端，已经算阻断项。",
             "start": "00:20", "end": "00:45"},
            {"meeting_id": "seed-2026-12-15-roadmap-followup", "date": "2026-12-15", "change": "modified",
             "summary": "移动端访问：先上线 PWA，原生 App 延至 Q3",
             "evidence": "陈岚：决策：PWA 先行，原生放 Q3。", "start": "02:15", "end": "03:00"},
        ],
    },
    {
        "id": "req-onboarding-redesign", "customer": "未明确",
        "summary": "新用户引导流程改版，先上线 A 版本", "status": "open",
        "first_seen": "seed-2026-12-08-roadmap", "last_seen": "seed-2026-12-15-roadmap-followup",
        "history": [
            {"meeting_id": "seed-2026-12-08-roadmap", "date": "2026-12-08", "change": "new",
             "summary": "新用户引导流程改版",
             "evidence": "倪静：新引导流程 mockup 这版反馈不错。", "start": "02:25", "end": "03:00"},
            {"meeting_id": "seed-2026-12-15-roadmap-followup", "date": "2026-12-15", "change": "modified",
             "summary": "新用户引导流程改版，先上线 A 版本",
             "evidence": "陈岚：引导改版 A 版本进入开发。", "start": "02:15", "end": "03:00"},
        ],
    },
    {
        "id": "req-csv-export-fix", "customer": "企业客户",
        "summary": "CSV 导出错误已修复", "status": "open",
        "first_seen": "seed-2026-12-08-roadmap", "last_seen": "seed-2026-12-15-roadmap-followup",
        "history": [
            {"meeting_id": "seed-2026-12-08-roadmap", "date": "2026-12-08", "change": "new",
             "summary": "修复 CSV 导出错误",
             "evidence": "唐凯：CSV 导出 bug 客户投诉很多。", "start": "03:25", "end": "03:50"},
            {"meeting_id": "seed-2026-12-15-roadmap-followup", "date": "2026-12-15", "change": "modified",
             "summary": "CSV 导出错误已修复",
             "evidence": "陈岚：CSV 修复已合并，12 月 14 日解决。", "start": "02:15", "end": "03:00"},
        ],
    },
    {
        "id": "req-passkeys", "customer": "未明确",
        "summary": "支持 Passkey 无密码登录（分阶段）", "status": "open",
        "first_seen": "seed-2026-11-25-auth", "last_seen": "seed-2026-11-25-auth",
        "history": [
            {"meeting_id": "seed-2026-11-25-auth", "date": "2026-11-25", "change": "new",
             "summary": "支持 Passkey 无密码登录（分阶段）",
             "evidence": "林晓：目标是用 passkey 替代密码。", "start": "00:00", "end": "00:25"},
        ],
    },
    {
        "id": "req-legacy-auth-compat", "customer": "老系统客户",
        "summary": "兼容旧系统登录方式并提供迁移路径", "status": "open",
        "first_seen": "seed-2026-11-25-auth", "last_seen": "seed-2026-11-25-auth",
        "history": [
            {"meeting_id": "seed-2026-11-25-auth", "date": "2026-11-25", "change": "new",
             "summary": "兼容旧系统登录方式并提供迁移路径",
             "evidence": "陈默：老系统还有客户在用，不能一步切换，建议分阶段。", "start": "00:25", "end": "01:05"},
        ],
    },
    {
        "id": "req-batch-api", "customer": "企业客户",
        "summary": "批量处理 API", "status": "open",
        "first_seen": "seed-2026-12-10-strategy", "last_seen": "seed-2026-12-10-strategy",
        "history": [
            {"meeting_id": "seed-2026-12-10-strategy", "date": "2026-12-10", "change": "new",
             "summary": "批量处理 API",
             "evidence": "赵琪：批量处理 API 是现有客户扩量的第一阻塞。", "start": "01:10", "end": "01:50"},
        ],
    },
    {
        "id": "req-custom-fields", "customer": "全部客户",
        "summary": "自定义字段抽取模板", "status": "open",
        "first_seen": "seed-2026-12-10-strategy", "last_seen": "seed-2026-12-10-strategy",
        "history": [
            {"meeting_id": "seed-2026-12-10-strategy", "date": "2026-12-10", "change": "new",
             "summary": "自定义字段抽取模板",
             "evidence": "韩磊：自定义字段模板也高优。", "start": "01:50", "end": "02:30"},
        ],
    },
    {
        "id": "req-webhooks", "customer": "技术型客户",
        "summary": "Webhook 集成", "status": "open",
        "first_seen": "seed-2026-12-10-strategy", "last_seen": "seed-2026-12-10-strategy",
        "history": [
            {"meeting_id": "seed-2026-12-10-strategy", "date": "2026-12-10", "change": "new",
             "summary": "Webhook 集成",
             "evidence": "唐凯：Webhook 集成可以排在批量 API 之后。", "start": "02:30", "end": "03:10"},
        ],
    },
]


def main() -> None:
    for meeting, structured, minutes in [
        (roadmap, roadmap_structured, roadmap_minutes),
        (followup, followup_structured, followup_minutes),
        (auth, auth_structured, auth_minutes),
        (strategy, strategy_structured, strategy_minutes),
    ]:
        _write_meeting(meeting, structured, minutes)

    registry_path = DATA_DIR / "requirements.json"
    registry = {"requirements": []}
    if registry_path.exists():
        registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    by_id = {item.get("id"): item for item in registry.get("requirements", [])}
    for item in REQUIREMENTS:
        by_id[item["id"]] = item
    registry["requirements"] = list(by_id.values())
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"seeded {len(meetings := [roadmap, followup, auth, strategy])} meetings in {DATA_DIR}")


if __name__ == "__main__":
    main()
