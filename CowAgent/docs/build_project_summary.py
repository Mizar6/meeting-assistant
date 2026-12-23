from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
BLUE = RGBColor(0x2F, 0x5B, 0xFF)
GRAY = RGBColor(0x62, 0x6E, 0x7A)
LIGHT = "F3F6FA"
HEADER_FILL = "1F3A5F"

OUT = Path(__file__).resolve().parent.parent / "智能会议助手_项目总结与五人任务分工.docx"
ARCHITECTURE_IMAGE = Path(__file__).resolve().parent / "assets" / "architecture.png"
FONT = "微软雅黑"


def set_run_font(run, size=10.5, bold=False, color=None, name=FONT):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=70, start=80, bottom=70, end=80):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def add_paragraph(doc, text="", size=10.5, bold=False, color=None, style=None):
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.first_line_indent = Pt(0)
    if text:
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold, color=color)
    return p


def add_lead_paragraph(doc, lead, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.35
    r1 = p.add_run(lead)
    set_run_font(r1, size=10.5, bold=True, color=NAVY)
    r2 = p.add_run(text)
    set_run_font(r2, size=10.5)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.3
    run = p.add_run(text)
    set_run_font(run, size=10.5)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=16, bold=True, color=NAVY)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True, color=BLUE)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=10.5, bold=True, color=NAVY)
    return p


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, size=8.5, color=GRAY)
    return p


def add_table(doc, headers, rows, widths, font_size=8.8, first_col_bold=False):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    for idx, width in enumerate(widths):
        table.columns[idx].width = Cm(width)
    header_row = table.rows[0]
    tr_pr = header_row._tr.get_or_add_trPr()
    header_cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(header_cant_split)
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    for idx, header in enumerate(headers):
        cell = header_row.cells[idx]
        cell.width = Cm(widths[idx])
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell)
        shade(cell, HEADER_FILL)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(header)
        set_run_font(run, size=font_size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    for row_idx, row in enumerate(rows):
        new_row = table.add_row()
        tr_pr = new_row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        cells = new_row.cells
        for idx, value in enumerate(row):
            cell = cells[idx]
            cell.width = Cm(widths[idx])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if row_idx % 2 == 1:
                shade(cell, LIGHT)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.18
            run = p.add_run(str(value))
            set_run_font(
                run,
                size=font_size,
                bold=bool(first_col_bold and idx == 0),
            )
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_callout(doc, title, body, fill="EAF2F7"):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(17)
    cell = table.cell(0, 0)
    cell.width = Cm(17)
    set_cell_margins(cell, top=120, start=140, bottom=120, end=140)
    shade(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    r1 = p.add_run(title)
    set_run_font(r1, size=10.5, bold=True, color=NAVY)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.3
    r2 = p2.add_run(body)
    set_run_font(r2, size=9.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_page_number(paragraph):
    run = paragraph.add_run("第 ")
    set_run_font(run, size=8, color=GRAY)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run2 = paragraph.add_run()
    run2._r.append(fld_begin)
    run2._r.append(instr)
    run2._r.append(fld_end)
    set_run_font(run2, size=8, color=GRAY)
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, size=8, color=GRAY)


def add_key_numbers(doc, items):
    table = doc.add_table(rows=2, cols=len(items))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    for idx, (number, label) in enumerate(items):
        table.columns[idx].width = Cm(17 / len(items))
        for row_idx in (0, 1):
            cell = table.cell(row_idx, idx)
            cell.width = Cm(17 / len(items))
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell, top=95, start=45, bottom=95, end=45)
            if row_idx == 0:
                shade(cell, "EAF2F7")
        p = table.cell(0, idx).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(number)
        set_run_font(run, size=16, bold=True, color=BLUE)
        p2 = table.cell(1, idx).paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(0)
        run2 = p2.add_run(label)
        set_run_font(run2, size=8.5, color=GRAY)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.9)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    # Header / footer for pages after the cover.
    header_p = section.header.paragraphs[0]
    header_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = header_p.add_run("智能会议助手 · 项目总结")
    set_run_font(hr, size=8, color=GRAY)
    footer_p = section.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer_p.add_run("智能会议助手 · 项目总结    ")
    set_run_font(fr, size=8, color=GRAY)
    add_page_number(footer_p)

    # Cover
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(70)
    r = p.add_run("PROJECT SUMMARY / 2026")
    set_run_font(r, size=10, bold=True, color=BLUE)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("智能会议助手")
    set_run_font(r, size=32, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(20)
    r = p.add_run("项目总结、五人任务分工与完成指标")
    set_run_font(r, size=16, color=GRAY)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(34)
    r = p.add_run("从录音到结论，从会议到可执行的任务。")
    set_run_font(r, size=12, color=NAVY)

    meta = doc.add_table(rows=5, cols=2)
    meta.alignment = WD_TABLE_ALIGNMENT.LEFT
    meta.autofit = False
    meta.style = "Table Grid"
    meta_values = [
        ("项目名称", "智能会议助手"),
        ("版本", "v1.0"),
        ("日期", "2026 年 12 月 23 日"),
        ("交付形态", "Windows 本地运行 / 浏览器工作台"),
        ("协作方式", "语音与采集层、数据与服务层、智能体层、应用与表现层、质量与交付层"),
    ]
    for idx, (label, value) in enumerate(meta_values):
        meta.columns[0].width = Cm(3.0)
        meta.columns[1].width = Cm(14.0)
        c0, c1 = meta.rows[idx].cells
        c0.width = Cm(3.0)
        c1.width = Cm(14.0)
        for cell in (c0, c1):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell, top=100, start=120, bottom=100, end=120)
        shade(c0, "EAF2F7")
        p0 = c0.paragraphs[0]
        p1 = c1.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        p1.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(label)
        r1 = p1.add_run(value)
        set_run_font(r0, size=9, bold=True, color=NAVY)
        set_run_font(r1, size=9.5)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(80)
    r = p.add_run("智能会议助手项目组\n内部资料")
    set_run_font(r, size=9, color=GRAY)
    doc.add_page_break()

    # Abstract
    add_h1(doc, "摘要")
    add_paragraph(
        doc,
        "智能会议助手面向本地会议场景，目标是把“开完就散”的会议转变为可回看、可追踪、可追问的结构化知识。"
        "系统打通了 Windows 系统声与麦克风实时采集、录音文件上传、语音转写、说话人分离、会议纪要生成、"
        "需求/任务/决策抽取、跨会议问答以及 Markdown/Word 导出，并把核心能力沉淀为可复用的会议 MCP 工具与 REST 接口。",
    )
    add_paragraph(
        doc,
        "当前版本已完成本地联调：演示库包含 5 场会议、9 条需求、17 项任务；会议 MCP 服务提供 14 个工具，"
        "会议 REST API 提供 26 个路由。模型侧配置为 DeepSeek，会议纪要、结构化抽取与跨会议问答统一走在线模型；"
        "WhisperLiveKit 负责语音转写与说话人分离。",
    )
    add_paragraph(
        doc,
        "项目采用五人协作，按结构层对应：A 负责智能体层并做项目收口，B 负责语音与采集层，"
        "C 负责数据与服务层，D 负责应用与表现层，E 负责质量与交付层。下文给出结构图、职责边界、任务拆分和验收结果。",
    )
    add_caption(doc, "关键数字")
    add_key_numbers(
        doc,
        [
            ("5", "场会议"),
            ("9", "条需求"),
            ("17", "项任务"),
            ("14", "个 MCP 工具"),
            ("26", "个 REST 路由"),
            ("5", "人团队"),
        ],
    )
    add_callout(
        doc,
        "项目结论",
        "核心闭环已完成：采集或上传 → 转写与说话人分离 → 纪要生成 → 需求/任务/决策抽取 → 跨会议问答 → 导出与检索。"
        "当前版本适合在 Windows 本机试运行；真实腾讯会议现场验收、全栈 Docker 容器化和 Vue 前端迁移作为后续工作。",
        fill="F4F7F4",
    )
    doc.add_page_break()

    # Contents
    add_h1(doc, "目录")
    contents = [
        "一、项目目标与范围",
        "二、总体架构与运行链路",
        "三、已完成功能清单",
        "四、五层协作与团队边界",
        "五、各层任务与完成指标",
        "六、里程碑与集成节奏",
        "七、验收结果与质量指标",
        "八、关键问题与解决方案",
        "九、当前交付边界与后续工作",
        "十、交付物清单",
        "附录：演示数据来源",
    ]
    for line in contents:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.left_indent = Cm(0.2)
        r = p.add_run(line)
        set_run_font(r, size=10.5, color=NAVY)
    doc.add_page_break()

    # 1. Goals
    add_h1(doc, "一、项目目标与范围")
    add_h2(doc, "1.1 业务目标")
    add_paragraph(
        doc,
        "会议结束后，结论、需求、任务和分歧往往散落在聊天记录、个人笔记和口头约定中。项目希望用一套本地优先的会议工作台，"
        "把会议音频转换为可检索、可追踪、可验证的结构化材料，并让智能体基于会议原文回答跨会议问题。",
    )
    add_h2(doc, "1.2 核心用户场景")
    for line in [
        "会议进行中：实时采集系统声与麦克风，结束后自动入库。",
        "会后补录：上传录音文件，自动转写、分段、分离说话人并生成纪要。",
        "会议追踪：按会议查看需求、行动项与已定决策。",
        "跨会议问答：询问上次会议决定了什么、领导交代了哪些任务、客户需求有哪些更新。",
        "知识沉淀：搜索会议，导出 Markdown / Word，并保留会话历史。",
    ]:
        add_bullet(doc, line)
    add_h2(doc, "1.3 范围边界")
    add_paragraph(
        doc,
        "本期交付以本地 Windows 运行为主，覆盖会议采集、上传、转写、纪要、结构化、检索、问答和导出。"
        "真实腾讯会议桌面端的现场音频验收、全栈 Docker 容器化、Vue 前端迁移与日历/任务平台同步列为后续工作。",
    )

    # 2. Architecture
    add_h1(doc, "二、总体架构与运行链路")
    add_h2(doc, "2.1 系统结构图")
    add_paragraph(
        doc,
        "整个系统按“四层主链路 + 一层横向质量保障”组织：语音与采集层接住声音，数据与服务层把会议沉淀为数据，"
        "智能体层负责理解和生成，应用与表现层把能力交付给人，质量与交付层贯穿测试、数据、文档和上线。",
    )
    doc.add_picture(str(ARCHITECTURE_IMAGE), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_caption(doc, "图 1 智能会议助手系统结构图（五位成员按结构层对应）")

    add_h2(doc, "2.2 结构图解读")
    add_bullet(
        doc,
        "语音与采集层（B）：负责 Windows 系统声/麦克风采集和音频文件上传，统一输出 16 kHz 单声道 PCM；"
        "WhisperLiveKit 把 PCM 转成带时间戳和 speaker 的分段。",
    )
    add_bullet(
        doc,
        "数据与服务层（C）：把一次会议写入 JSON 会议库，维护需求 registry、任务/决策和聊天会话；"
        "同时通过 REST API 向前端提供统一数据契约。",
    )
    add_bullet(
        doc,
        "智能体层（A）：CowAgent 调度 14 个会议 MCP 工具和 2 个技能，调用 DeepSeek 生成纪要、抽取结构化信息，"
        "并基于会议历史回答问题。",
    )
    add_bullet(
        doc,
        "应用与表现层（D）：React 工作台把录音、上传、纪要、需求、任务、问答和会话组织成可操作的四个页面；"
        "生产构建由 8770 托管。",
    )
    add_bullet(
        doc,
        "质量与交付层（E）：横跨全链路，负责测试用例、端到端验收、种子数据、启动脚本、文档和最终交付；"
        "它不直接进入业务数据流，但决定系统是否可复现、可验收。",
    )
    add_paragraph(
        doc,
        "结构上的关键选择是“分层解耦、接口固定”：B 的语音模型可以替换，A 的模型可以在 DeepSeek 与本地 Ollama 间切换，"
        "D 只依赖 C 暴露的 JSON 接口；C 又同时承接 B 的转写结果和 A 的读写请求。这样每一层都能独立演进，"
        "也便于把任务分给不同的成员。",
    )

    add_h2(doc, "2.3 组件与端口")
    add_table(
        doc,
        ["组件", "端口 / 路径", "职责"],
        [
            ["Windows 采集客户端", "meeting/capture_client.py", "WASAPI loopback + 麦克风混音，16 kHz 单声道 PCM，WebSocket 推流"],
            ["WhisperLiveKit", "8000", "FunASR/SenseVoice 转写、Sortformer 说话人分离、文件转写接口"],
            ["Ingest API", "8765", "接收采集会话或上传转写结果，写入会议库"],
            ["会议 MCP 服务", "stdio（CowAgent 调用）", "14 个会议工具：查询、纪要、结构化、需求、任务、决策"],
            ["CowAgent + DeepSeek", "9899", "Agent 对话、外部 OpenAI 兼容接口、DeepSeek 模型"],
            ["会议 REST API / 静态站点", "8770", "会议、上传、需求、任务、会话控制；同时托管构建后的前端"],
            ["React 会议工作台", "8770（生产）/ 5174（开发）", "会议、需求、任务、问答四个页面"],
        ],
        [4.0, 5.2, 7.8],
        font_size=8.6,
    )

    add_h2(doc, "2.4 技术栈现状")
    add_table(
        doc,
        ["层级", "当前实现", "说明"],
        [
            ["前端", "React 19 + Vite 8 + TypeScript", "Markdown 渲染、会议/需求/任务/问答页面、上传与采集控制"],
            ["会议 API", "Python 标准库 HTTP 服务", "REST 路由、上传代理、会话存储、静态站点托管"],
            ["转写服务", "WhisperLiveKit（FastAPI）", "FunASR/SenseVoice + Sortformer；支持中英混说与时间戳分段"],
            ["智能体", "CowAgent + 14 个会议 MCP 工具 + DeepSeek", "纪要编译器、结构化抽取、跨会议问答与外部 API"],
            ["数据存储", "JSON 文件", "每场会议一个文件；需求 registry；聊天会话文件"],
            ["运行环境", "Windows 本地脚本", "`start-cowagent.ps1`、`start-wlk.ps1`；Docker 尚未全栈打包"],
        ],
        [2.5, 7.0, 7.5],
        font_size=8.8,
    )

    doc.add_page_break()
    add_h2(doc, "2.5 代码目录结构")
    add_paragraph(
        doc,
        "项目按“会议能力、会议前端、Agent 技能、启动脚本和文档”组织；语音服务 WhisperLiveKit 作为独立仓库/服务运行。",
    )
    tree = doc.add_table(rows=1, cols=1)
    tree.alignment = WD_TABLE_ALIGNMENT.CENTER
    tree.autofit = False
    tree_cell = tree.cell(0, 0)
    tree_cell.width = Cm(17)
    set_cell_margins(tree_cell, top=110, start=160, bottom=110, end=160)
    shade(tree_cell, "F3F6FA")
    p_tree = tree_cell.paragraphs[0]
    p_tree.paragraph_format.space_after = Pt(0)
    p_tree.paragraph_format.line_spacing = 1.15
    r_tree = p_tree.add_run(
        "CowAgent/\n"
        "├─ meeting/\n"
        "│  ├─ server.py                14 个会议 MCP 工具\n"
        "│  ├─ frontend_api.py           REST / 上传 / 会话 / 静态站点\n"
        "│  ├─ capture_client.py         Windows 采集客户端\n"
        "│  ├─ ingest_server.py          8765 入库接口\n"
        "│  └─ seed_public_samples.py    演示数据\n"
        "├─ meeting_frontend/\n"
        "│  ├─ src/App.tsx               四个页面与交互\n"
        "│  ├─ src/api.ts                REST 客户端\n"
        "│  └─ preview/                  布局与结构图预览\n"
        "├─ skills/\n"
        "│  ├─ meeting-minutes/          纪要技能\n"
        "│  └─ meeting-qa/               问答技能\n"
        "├─ start-cowagent.ps1           本地启动\n"
        "├─ start-wlk.ps1                转写服务启动\n"
        "└─ docs/                        项目文档与结构图"
    )
    set_run_font(r_tree, size=9, name="Courier New")

    add_caption(doc, "结构层与代码位置对应")
    add_table(
        doc,
        ["结构层", "关键文件 / 目录", "成员", "说明"],
        [
            ["语音与采集层", "meeting/capture_client.py；WhisperLiveKit；start-wlk.ps1", "B", "采集、转写、说话人分离"],
            ["数据与服务层", "meeting/ingest_server.py；meeting/frontend_api.py；meeting/server.py", "C", "入库、REST、会话、模型接入"],
            ["智能体层", "meeting/server.py；skills/meeting-minutes；skills/meeting-qa", "A", "14 个 MCP 工具、纪要、问答"],
            ["应用与表现层", "meeting_frontend/src/", "D", "四页工作台、采集/上传、搜索与会话"],
            ["质量与交付层", "meeting/seed_public_samples.py；docs/；start-cowagent.ps1", "E", "测试、种子数据、文档、启动"],
        ],
        [3.0, 7.7, 1.5, 4.8],
        font_size=8.4,
    )

    # 3. Features
    doc.add_page_break()
    add_h1(doc, "三、已完成功能清单")
    add_table(
        doc,
        ["功能域", "当前实现", "验收结果"],
        [
            ["实时采集", "系统声 loopback + 默认麦克风混音，16 kHz 单声道 PCM，WebSocket 推送到 WhisperLiveKit；按 Enter 停止", "20 秒采集测试通过，结果自动入库"],
            ["录音上传", "`POST /api/meetings/upload` 接收原始音频，转发 WhisperLiveKit，`diarized_json` 失败时回退 `verbose_json`", "15.93 秒样例 → 7 个分段、3 个说话人"],
            ["语音转写", "FunASR/SenseVoice 支持中英混说与时间戳分段；CPU 运行", "样例音频可转写；无 GPU 依赖"],
            ["说话人分离", "Sortformer 后端；禁用 JIT、清空 CUDA 可见设备避免驱动崩溃", "样例分出 3 个说话人；接口返回 speaker"],
            ["会议纪要", "LLM 生成 Markdown 纪要，含基本信息、参会人/职位、议题、结论、分歧、决策、未定事项、发言统计", "样张 1117 字；结构完整"],
            ["导出", "保存 Markdown 并生成 Word；支持一键导出", "Word 导出成功"],
            ["结构化抽取", "抽取需求、行动项、已定决策、问题与风险；维护跨会议需求历史", "5 场会议、9 条需求、17 项任务"],
            ["需求/任务页面", "按来源会议分组；支持按会议标题/日期搜索；当前不提供完成勾选框", "页面分组、搜索、状态展示可用"],
            ["跨会议问答", "CowAgent + 会议工具 + DeepSeek；支持需求更新、任务归属、历史决策等提问", "3 类示例问题可回答"],
            ["会话管理", "服务端 JSON 会话；新建/切换/删除；消息持久化；以 `conversation_id` 隔离智能体上下文", "会话创建、发送、读取、删除通过"],
            ["旧前端处理", "移除旧 CowAgent 的日志、集成、配置页面；9899 根路径 303 跳转到 8770；保留 `/v1/chat/completions`", "9899 跳转、旧页面不可达，问答 API 正常"],
            ["演示数据", "4 场公开样例改编会议 + 1 场示例会议；含需求变更历史与行动项", "可重复 seed；数据可检索"],
        ],
        [2.6, 8.2, 6.2],
        font_size=8.6,
    )

    # 4. Roles
    doc.add_page_break()
    add_h1(doc, "四、五层协作与团队边界")
    add_paragraph(
        doc,
        "以下用“成员 A—E”占位，实际使用时替换为成员姓名。每个成员对应结构图中的一个层，同时明确上下游接口，"
        "避免出现“都能做、都没人收口”的情况。",
    )
    add_table(
        doc,
        ["成员", "角色", "主责范围", "关键产出"],
        [
            ["成员 A", "智能体层 / 项目收口", "需求范围、纪要规范、数据模型、Agent 工具与技能、问答验收、项目收口", "功能清单、会议 schema、14 个会议工具、2 个技能、验收结论"],
            ["成员 B", "语音与采集层", "Windows 采集、设备兼容、转写、说话人分离、启动配置", "capture_client.py、转写链路、说话人分离结果、启动脚本"],
            ["成员 C", "数据与服务层", "会议存储、Ingest、REST API、上传接口、聊天会话、模型接入、旧前端跳转", "存储结构、26 个 REST 路由、DeepSeek 配置、旧页面跳转"],
            ["成员 D", "应用与表现层", "工作台壳层、四个页面、采集/上传交互、纪要详情、会话 UI、视觉收敛", "React 工作台、构建产物、搜索/分组/会话交互、旧页面摘除"],
            ["成员 E", "质量与交付层", "测试用例、端到端验收、种子数据、启动脚本、文档与交付检查", "测试记录、5/9/17 演示库、README/API 文档、验收报告"],
        ],
        [1.8, 3.4, 7.2, 4.6],
        font_size=8.8,
    )
    add_h2(doc, "4.1 协作接口")
    for line in [
        "B → C：采集或文件转写产生 `speaker / start / end / text` 分段，交给 Ingest API；C 负责入库和 REST 输出。",
        "C → D：前端只依赖 REST JSON；会议查询、纪要、结构化、需求/任务、采集状态、会话管理均通过 HTTP 访问。",
        "A → C/D：A 负责字段、提示词和纪要模板；C 实现数据与工具，D 按接口呈现。",
        "D → E：D 交付构建产物和页面操作路径；E 按用户流程做端到端验收。",
        "E → A：E 汇总阻塞问题与验收证据；A 做最终收口。",
    ]:
        add_bullet(doc, line)

    # 5. Tasks
    doc.add_page_break()
    add_h1(doc, "五、各层任务与完成指标")
    add_paragraph(
        doc,
        "以下任务按结构层拆分。完成指标尽量写成可检查的结果；实际执行时可按周滚动更新状态。",
    )

    task_tables = {
        "成员 A｜智能体层": [
            ["A1", "明确目标用户、5 条核心流程和范围边界", "5 条核心流程都有对应模块与验收项；范围边界明确", "已验收"],
            ["A2", "定义会议纪要模板与编译器提示词", "模板覆盖基本信息、参会人/职位、议题、结论/分歧、决策、未定事项、发言统计", "已验收"],
            ["A3", "定义会议/需求/任务/决策/会话模型；交付 14 个 MCP 工具", "14/14 工具可调用；5 场会议、9 条需求、17 项任务可查询", "已验收"],
            ["A4", "交付 meeting-minutes、meeting-qa 两个技能与 AGENT.md", "2 个技能可加载；问答能调用需求/任务/决策工具", "已验收"],
            ["A5", "设计跨会议问答场景并验收", "需求更新、任务归属、历史决策 3 类问题验证通过", "已验收"],
            ["A6", "维护任务看板、接口清单和最终验收结论", "5 人任务无遗漏；阻塞项闭环；验收有记录", "已完成"],
        ],
        "成员 B｜语音与采集层": [
            ["B1", "实现 Windows 系统声 loopback + 麦克风混音；16 kHz 单声道 PCM；WebSocket 推送", "设备可枚举；20 秒采集测试通过；结果进入 WhisperLiveKit", "已验收"],
            ["B2", "设备选择、默认设备与异常处理，保证不依赖虚拟声卡", "`--list-devices` 可用；可指定 speaker/microphone；设备缺失有明确报错", "已验收"],
            ["B3", "配置 FunASR/SenseVoice 转写与时间戳分段", "15.93 秒样例得到 7 个带时间戳分段；中英混说可识别", "已验收"],
            ["B4", "接入 Sortformer 说话人分离并稳定运行", "样例分出 3 个说话人；返回 speaker 字段；无 CUDA 崩溃", "已验收"],
            ["B5", "对接 `/v1/audio/transcriptions`，支持 diarized_json 与 verbose_json 回退", "文件上传转写成功；无说话人分离服务时仍可回退", "已验收"],
            ["B6", "整理 WhisperLiveKit 启动脚本与环境变量", "一条命令启动；8000 健康检查通过；文档可复现", "已验收"],
        ],
        "成员 C｜数据与服务层": [
            ["C1", "实现会议 JSON 存储、需求 registry、任务/决策读取", "5 场会议、9 条需求、17 条任务可查询；需求历史可追溯", "已验收"],
            ["C2", "实现 Ingest API 与输入校验", "8765 健康检查通过；合法数据入库；非法输入有错误返回", "已验收"],
            ["C3", "实现会议 REST API", "26 个路由可用；健康检查、会议、需求、任务、决策、采集状态可访问", "已验收"],
            ["C4", "实现上传接口：接收原始音频并转写入库", "15.93 秒音频上传成功；7 个分段、3 个说话人；失败有明确报错", "已验收"],
            ["C5", "实现聊天会话持久化与 CRUD", "创建、发送、读取、列表、删除通过；消息刷新后仍存在；按会话隔离", "已验收"],
            ["C6", "接入 DeepSeek 并统一纪要/问答模型", "`deepseek-flash` 可用；编译器和对话均返回成功；密钥不暴露到前端", "已验收"],
            ["C7", "处理旧 CowAgent 前端并保留后端 API", "9899 根路径 303 跳转 8770；旧日志/集成/配置页面不可达；`/v1/chat/completions` 仍可用", "已验收"],
            ["C8", "补齐状态/搜索与会话相关接口", "需求/任务状态接口、会议搜索数据、会话列表接口均有响应", "已完成"],
        ],
        "成员 D｜应用与表现层": [
            ["D1", "搭建 React 工作台壳层与会议/需求/任务/问答四页", "构建通过；4 个页面可切换；信息架构清晰", "已验收"],
            ["D2", "实现录音与上传交互", "采集可启停；上传可选文件；上传后自动生成纪要流程可走通", "已验收"],
            ["D3", "实现纪要详情、转写、结构化、发言统计与导出", "4 个标签页；纪要编辑/保存/导出 Word；说话人映射与统计可用", "已验收"],
            ["D4", "实现需求/任务按来源会议分组与会议搜索", "分组标题带会议名和日期；搜索按会议标题/日期过滤；页面移除完成勾选框", "已验收"],
            ["D5", "实现问答会话列表与消息持久化", "支持新建/切换/删除会话；刷新或切页后历史消息仍在；会话标题自动生成", "已验收"],
            ["D6", "收敛视觉并摘除旧页面入口", "移除大标题；无明显日志/集成/配置入口；旧 CowAgent 页面 303 跳新前端", "已验收"],
            ["D7", "将构建产物接入 8770 生产访问", "`npm run build` 通过；8770 可直接访问；5174 开发模式保留", "已验收"],
        ],
        "成员 E｜质量与交付层": [
            ["E1", "编写功能验收用例与检查清单", "覆盖采集、上传、转写、纪要、导出、搜索、会话 7 条主线", "已验收"],
            ["E2", "完成端到端验收", "15.93 秒样例 → 7 个分段 / 3 个说话人 → 1117 字纪要；导出、搜索、会话测试通过", "已验收"],
            ["E3", "准备可复现种子数据", "4 场公开样例改编 + 1 场示例；5 场会议、9 条需求、17 项任务；脚本可重复执行", "已验收"],
            ["E4", "核对启动脚本、端口和健康检查", "8770 / 8765 / 9899 / 8000 健康检查通过；启动顺序有说明", "已验收"],
            ["E5", "执行 DeepSeek、旧前端跳转、会话持久化回归", "核心流程通过；9899 跳转 303；问答 API 正常；0 个阻塞问题", "已验收"],
            ["E6", "整理 README、API 文档、数据来源和已知限制", "客户端/前端/后端文档齐全；命令可复现；已知限制有记录", "已完成"],
        ],
    }
    for title, rows in task_tables.items():
        add_h2(doc, title)
        add_table(
            doc,
            ["编号", "任务与交付物", "完成指标", "状态"],
            rows,
            [1.1, 5.7, 8.1, 2.1],
            font_size=8.3,
        )

    # 6. Milestones
    add_h1(doc, "六、里程碑与集成节奏")
    add_paragraph(doc, "建议按五个核心阶段推进；实际开发采用了迭代联调，联调阶段反复回归采集、上传、纪要与问答链路。")
    add_table(
        doc,
        ["阶段", "建议节奏", "牵头", "阶段交付与验收"],
        [
            ["1. 需求与架构", "第 1 周", "A", "范围、流程图、会议 schema、接口清单"],
            ["2. 语音与采集", "第 2 周", "B", "采集客户端、转写、说话人分离、启动脚本"],
            ["3. 数据与智能体", "第 3 周", "C + A", "会议库、Ingest、14 个 MCP 工具、DeepSeek 接入"],
            ["4. 前端与交互", "第 4 周", "D", "四个页面、采集/上传、纪要详情、会话管理"],
            ["5. 联调与验收", "第 5 周", "E", "端到端测试、种子数据、文档、验收记录"],
            ["6. 后续可选", "第 6 周起", "C / D / E", "全栈 Docker、Vue 迁移、真实腾讯会议现场验收"],
        ],
        [2.8, 2.2, 2.1, 9.9],
        font_size=8.8,
    )

    # 7. Acceptance
    add_h1(doc, "七、验收结果与质量指标")
    add_table(
        doc,
        ["验收维度", "指标", "当前结果"],
        [
            ["核心流程", "采集、上传、转写、纪要、导出、搜索、会话 7 条主线", "7/7 跑通"],
            ["数据", "5 场会议、9 条需求、17 项任务", "满足"],
            ["语音链路", "15.93 秒样例音频", "7 个分段、3 个说话人"],
            ["纪要内容", "基本信息、参会人/职位、议题、结论/分歧、决策、未定事项、发言统计", "模板完整；样张 1117 字"],
            ["会议工具", "14 个 MCP 工具", "14/14 可调用"],
            ["REST 接口", "会议、纪要、结构化、需求、任务、决策、上传、会话、采集控制", "26 个路由；健康检查通过"],
            ["会话", "新建、发送、读取、刷新恢复、删除", "通过"],
            ["旧页面", "9899 跳转 8770；日志/集成/配置不可达；问答 API 保留", "通过"],
            ["前端构建", "TypeScript 检查 + Vite 构建", "通过"],
            ["服务健康", "8770 / 8765 / 9899 / 8000", "4/4 返回 200"],
        ],
        [3.0, 8.8, 5.2],
        font_size=8.8,
    )

    # 8. Problems
    add_h1(doc, "八、关键问题与解决方案")
    add_table(
        doc,
        ["问题", "影响", "处理方式"],
        [
            ["WhisperLiveKit 子模块与模型下载问题", "转写服务无法启动", "补齐子模块；改用 FunASR/SenseVoice CPU 链路，设置镜像源"],
            ["CUDA 驱动在长上下文/说话人分离下崩溃", "转写或分离进程异常退出", "清空 CUDA 可见设备；关闭 Numba JIT；使用 CPU 稳定运行"],
            ["本地 8B 模型工具调用与速度不足", "纪要/问答质量与耗时不稳定", "配置 DeepSeek API；统一纪要编译与会议问答模型"],
            ["缺少桌面采集程序", "WhisperLiveKit 只能收到测试音频", "实现 WASAPI loopback + 麦克风采集客户端，支持默认设备和自定义设备"],
            ["前端切页后聊天记录丢失", "AI 上一次回答消失，无法多会话", "会话落盘到 `chat_sessions.json`；前端会话列表与 `conversation_id` 重连"],
            ["旧 CowAgent 前端页面干扰", "日志/集成/配置入口仍可见", "移除旧菜单与页面模板；9899 根路径跳转 8770，保留后端 API"],
            ["演示库为空", "验收时没有内容", "编写 seed 脚本，从公开会议样例改编 4 场会议，并保留 1 场示例"],
        ],
        [4.8, 4.2, 8.0],
        font_size=8.5,
    )

    # 9. Boundaries
    add_h1(doc, "九、当前交付边界与后续工作")
    add_h2(doc, "9.1 已知边界")
    for line in [
        "当前版本以 Windows 本地运行和本地启动脚本为主；全栈 Docker Compose 打包尚未完成。",
        "前端实现为 React + Vite；原需求中的 Vue 迁移尚未进行；会议 REST API 为 Python 标准 HTTP 服务，转写服务为 FastAPI。",
        "真实腾讯会议桌面端音频已用 TTS 样例和文件上传验证，仍建议在上线前做真实会议现场验收。",
        "当前产品或页面已完成搜索会议、按会议分组和会话持久化；新的表格/左右分栏布局仍处于预览，尚未替换生产页面。",
        "需求/任务页已按最新要求移除完成勾选框；状态字段仍保留在后端和展示中。",
        "DeepSeek 密钥保存在本地配置中；交付到其他电脑时应改为环境变量或密钥管理服务。",
    ]:
        add_bullet(doc, line)
    add_h2(doc, "9.2 后续工作建议")
    add_table(
        doc,
        ["后续事项", "建议负责人", "完成指标"],
        [
            ["全栈 Docker 化：会议 API、前端、WhisperLiveKit、Agent 依赖", "C + E", "一条 compose 启动；服务健康；数据卷持久化"],
            ["Vue + FastAPI 前端/接口迁移", "D + C", "Vue 构建通过；REST 契约不变；旧 URL 兼容"],
            ["真实腾讯会议采集验收", "B + E", "连续 3 场会议采集完整；系统声与麦克风均入转写"],
            ["需求/任务表格式布局替换", "D", "生产页面与预览结构一致；搜索和分组不回归"],
            ["密钥与隐私治理", "C", "密钥进入环境变量/密钥库；日志脱敏；权限策略明确"],
        ],
        [7.4, 2.4, 7.2],
        font_size=8.7,
    )

    # 10. Deliverables
    add_h1(doc, "十、交付物清单")
    add_table(
        doc,
        ["模块", "路径", "说明"],
        [
            ["会议 MCP 服务", "meeting/server.py", "14 个会议工具；纪要编译、结构化抽取、需求/任务/决策查询"],
            ["会议 REST / 前端托管", "meeting/frontend_api.py", "26 个路由；上传、会话、旧前端跳转、静态站点"],
            ["采集客户端", "meeting/capture_client.py", "WASAPI loopback + 麦克风；16 kHz PCM；WebSocket"],
            ["Ingest 服务", "meeting/ingest_server.py", "8765 入库接口；输入校验"],
            ["种子数据脚本", "meeting/seed_public_samples.py", "4 场公开样例改编会议；合并需求历史"],
            ["会议前端", "meeting_frontend/", "React + Vite 工作台；生产构建产物"],
            ["Agent 技能", "skills/meeting-minutes/、skills/meeting-qa/", "纪要生成与跨会议问答技能"],
            ["启动脚本", "start-cowagent.ps1、start-wlk.ps1", "Windows 本地启动与健康依赖顺序"],
            ["项目文档", "meeting/README.md、meeting_frontend/README.md", "架构、API、启动、数据来源与说明"],
        ],
        [4.0, 7.2, 5.8],
        font_size=8.7,
    )

    # Appendix
    add_h1(doc, "附录：演示数据来源")
    add_paragraph(
        doc,
        "演示库中的数据为公开会议样例的本地化改编，用于展示需求、任务、决策和跨会议变更，不代表真实客户数据。",
    )
    for line in [
        "https://github.com/asgard-ai-platform/skills/blob/main/ops-meeting-minutes/examples/sample_scenario.md",
        "https://github.com/tommy-ca/notion-skills/blob/main/plugins/notion-skills/skills/knowledge-capture/examples/example-meeting-summary.md",
        "https://github.com/coleam00/ottomator-agents/blob/main/docling-rag-agent/docling_basics/output/output_meeting-notes-2025-01-08.md",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(line)
        set_run_font(run, size=8.5, color=BLUE)

    add_callout(
        doc,
        "结语",
        "本项目已完成从录音到知识、从纪要到行动的闭环。下一阶段的重点不是继续堆功能，而是把真实腾讯会议现场验收、容器化交付、密钥治理和前端迁移做扎实，让系统从“能跑”走向“可交付、可维护”。",
        fill="F4F7F4",
    )

    def clean_runs(paragraphs):
        for paragraph in paragraphs:
            for run in paragraph.runs:
                if "`" in run.text:
                    run.text = run.text.replace("`", "")

    clean_runs(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                clean_runs(cell.paragraphs)

    doc.core_properties.title = "智能会议助手项目总结与五人任务分工"
    doc.core_properties.subject = "项目总结、任务分工、完成指标"
    doc.core_properties.author = "智能会议助手项目组"
    doc.save(OUT)
    print(f"saved {OUT}")


if __name__ == "__main__":
    build()
