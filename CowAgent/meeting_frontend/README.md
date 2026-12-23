# 小会 · 会议工作台前端

会议专用前端，使用 Vite + React + TypeScript。它不包含 CowAgent 原有的日志、集成、配置页面，只保留会议工作流：

- 会议：列表、录音启停、录音文件上传及自动转写/纪要、纪要查看/编辑/保存/导出、转写、结构化提取、参会人映射、发言统计
- 需求：按来源会议分组的当前需求，支持按会议标题/日期搜索
- 任务：按来源会议分组的行动项与已定决策，支持按会议标题/日期搜索
- 问答：调用会议智能体，带跨会议上下文；会话列表、新建/切换/删除会话，消息持久化

## 运行

先确认后端在运行：

```powershell
cd C:\Users\lucifer\Desktop\CowAgent
.\start-cowagent.ps1
```

然后启动前端：

```powershell
cd C:\Users\lucifer\Desktop\CowAgent\meeting_frontend
npm install
npm run dev
```

打开 `http://127.0.0.1:5174`（开发模式）。

后端 API 服务也会直接托管构建产物，所以生产访问地址是：

```text
http://127.0.0.1:8770/
```

改完前端后执行 `npm run build`，再刷新 `8770` 即可。`9899` 旧 CowAgent 前端现在会 303 跳转到 `8770`。

后端 REST API 默认在 `http://127.0.0.1:8770`，可通过 `VITE_API_BASE` 覆盖：

```powershell
$env:VITE_API_BASE = "http://127.0.0.1:8770"
npm run dev
```

## 设计方向

视觉概念是“会议录音带 / 安静的编辑台”，而不是通用 SaaS 卡片面板：

- 窄磁带跑边栏、竖向品牌字、深墨蓝与冷薄荷纸面
- 衬线中文标题 + 无衬线界面字；时间码使用等宽字
- 钴蓝作为操作色、珊瑚红只用于录音信号；暖金只用于已定决策
- 会议以时间轴式行列表而非卡片网格呈现
- 会议详情使用“纪要 / 转写 / 结构化 / 发言统计”四层，证据和出处始终贴近结论

## 页面

| 路由参数 | 页面 |
| --- | --- |
| `/` | 会议列表 |
| `/?meeting={id}` | 直接打开一场会议详情 |
| `/?meeting={id}&tab=stats` | 直接打开会议详情的发言统计（`minutes` / `transcript` / `structured` / `stats`） |
| `/?page=requirements` | 需求脉络 |
| `/?page=tasks` | 行动项 |
| `/?page=chat` | 问答 |

## 说明

`frontend-design` skill 安装在 `C:\Users\lucifer\.dsh\skills\frontend-design`，本前端按照该 skill 的设计流程完成。
