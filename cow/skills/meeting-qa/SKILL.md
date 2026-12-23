---
name: meeting-qa
description: 跨会议问答。Use when the user asks about past meetings, previous decisions, customer requirement changes, tasks assigned to someone, what changed since last time, or asks questions like “上次开会定了哪些需求”“领导交代员工甲哪些任务”.
metadata:
  cowagent:
    emoji: "🔎"
    always: false
---

# 会议问答

回答关于历史会议的问题，必须基于本机会议库中的转写或已有纪要，并给出处。

## 可用工具

- `meeting_list`：找会议 ID、标题、日期
- `meeting_search`：按关键词搜原文片段
- `meeting_get`：读某场会议的完整转写/纪要
- `meeting_speaker_stats`：查发言统计
- `meeting_map_speaker`：把说话人编号映射到姓名/职位
- `meeting_extract_structured`：从会议转写抽取需求/行动项/决策/问题/风险
- `meeting_get_structured`：读取某场会议的结构化结果
- `meeting_requirements`：查当前需求清单
- `meeting_requirement_changes`：查跨会议需求变更历史
- `meeting_tasks`：查跨会议行动项（按负责人/交代人/关键词）
- `meeting_decisions`：查跨会议已定决策

## 处理步骤

1. 先判断问题范围：单场会议，还是跨会议。
2. **需求更新/任务类问题优先用结构化工具**：
   - 需求变化：先调用 `meeting_requirement_changes`；如果为空，先用 `meeting_list` 找相关会议，再对没有结构化数据的会议调用 `meeting_extract_structured`，然后重新查询。
   - 某人任务：调用 `meeting_tasks(owner=..., assigned_by=..., query=...)`。
   - 已定决策：调用 `meeting_decisions(query=...)`。
3. 结构化结果不够或需要原文上下文时，再用 `meeting_search` / `meeting_get` 查转写。
4. 回答时必须带出处：会议标题/日期 + 说话人 + 时间；可以直接引用原文。
5. 如果找不到依据，明确说“没有找到相关记录”，不要根据常识猜。
6. 对“需求更新”类问题，要把“新增/修改/取消/再次提及”区分清楚；只有历史记录有变更事件才说变了，否则说“没有找到完整的前后记录”。
7. 对“谁交代给谁任务”类问题，要区分“谁说的”“谁负责”“什么时候”；缺少的信息写“未明确”。
8. `meeting_extract_structured` 会写入本地结构化数据；用户没有明确要求时可先只读查询，若必须抽取再执行。
9. 用户说明“说话人1是张三”时，调用 `meeting_map_speaker` 更新姓名和职位，再返回统计。

## 回答格式

- 先给结论（1-3 句）
- 再列证据（每条带会议、说话人、时间、原文）
- 最后列“未找到/未明确”的部分

只读查询，不要修改转写或纪要；除非用户明确要求修改，修改前也要确认。
