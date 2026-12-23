# 智能会议助手

这是已经配置好的 Windows 版本。仓库里只放源码、运行时和启动脚本；Python 依赖和语音模型在首次启动时自动安装/下载。

## 获取与启动

1. 先安装 Git for Windows（自带 Git LFS）。
2. 打开终端，执行：
   `git lfs install`
3. 克隆仓库：
   `git clone https://github.com/Mizar6/meeting-assistant.git`
4. 进入仓库目录，双击 **启动会议助手.bat**。
5. 等待窗口提示启动完成，浏览器会自动打开：
   `http://127.0.0.1:8770/`
6. 首次启动会自动安装 Python 依赖并下载语音模型，可能要等待较长时间。
7. 结束时双击 **停止会议助手.bat**。

仓库不包含本地的 `.venv` 和语音模型缓存，所以体积较小；首次启动会自动补齐。

## 仓库内容

- `CowAgent/`：会议后端、Agent、MCP 工具、接口服务和前端构建产物
- `WhisperLiveKit/`：语音转写与说话人分离服务
- `runtime/`：打包好的 Python 运行时
- `cow/`：Agent 工作空间、技能、会议示例数据和聊天数据
- `start.ps1` / `启动会议助手.bat`：一键启动
- `stop.ps1` / `停止会议助手.bat`：一键停止

## 启动后运行时

- 会议前端：`http://127.0.0.1:8770/`
- 会议入库服务：`8765`
- 语音转写服务：`8000`
- CowAgent：`9899`

## 注意事项

- 需要 Windows 10/11 x64。
- 需要联网使用 DeepSeek。首次启动前，请在 `CowAgent/config.json` 的 `deepseek_api_key` 中填入自己的密钥，或设置环境变量 `DEEPSEEK_API_KEY`。
- 这是公开仓库，不要把自己的密钥提交进去。
- 不要单独移动 `.venv`、`runtime`、`models` 文件夹；整个仓库一起移动即可。
- 启动脚本会自动根据当前路径修改内部路径，所以放到其他目录后仍可运行。
- 如果 8000 / 8765 / 8770 / 9899 端口已占用，启动脚本会跳过对应服务。
- 启动失败时查看 `logs/` 目录下的日志。
- 会议数据在 `cow/meetings/`，聊天记录在 `cow/chat_sessions.json`。
- 当前版本只保存转写文本、时间戳和说话人分段，不保存原始录音文件。
- 录音走 Windows WASAPI loopback，使用系统默认扬声器和默认麦克风；没有自动切换会议来源、没有回声消除。
