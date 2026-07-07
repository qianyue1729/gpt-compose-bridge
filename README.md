# GPT Harness

一个 Codex 式的全自动开发循环：**网页 ChatGPT 做全部推理，本地代码做全部执行**。

已打包为标准 Cursor Skill：[`.cursor/skills/gpt-harness/`](.cursor/skills/gpt-harness/SKILL.md)。
复制这个文件夹到任意项目的 `.cursor/skills/` 或个人的 `~/.cursor/skills/`，Cursor 就能识别并按需调用。

```text
harness 发 Task 包（目标 + 仓库事实 + 可选验收基线）
  → GPT 回 1-5 个 action 块（read/list/search/run/write/patch/agent）
  → harness 确定性执行、原样回传 Observation
  → 循环，直到 GPT 发 finish（如配置了 --check，harness 自己验证后才放行）
```

## 三层分工

| 层 | 角色 | 擅长 |
|----|------|------|
| 网页 GPT | 战略推理引擎 | 诊断、规划、决策 |
| Cursor agent（`agent` 动作，经 Cursor CLI/SDK） | 泛化子执行器 | 多文件阅读总结、调用链追踪、定位实现处、机械式多文件改动 |
| 确定性执行器 | 精确操作 | 读写文件、打补丁、跑命令；输出原样回传，不经任何模型转述 |

## 快速开始

```powershell
pip install playwright pyperclip
python -m playwright install chromium   # 如本机没有 Chrome

# 首次登录 chatgpt.com（会话持久化在 scripts/.chatgpt-profile，加入 .gitignore）
python .cursor/skills/gpt-harness/scripts/gpt_web_relay.py login

# 全自动跑一个任务，带验收门（推荐总是加 --check）
python .cursor/skills/gpt-harness/scripts/gpt_harness.py run --repo <项目路径> --new-chat `
  --check "python -m pytest -q" `
  --goal "目标描述：改哪里、验收标准、禁止碰哪些文件"

# 离线验证执行器本身（不需要浏览器/登录）
python .cursor/skills/gpt-harness/scripts/gpt_harness.py test-exec `
  --actions .cursor/skills/gpt-harness/scripts/test_actions_sample.md --repo .
```

## 核心机制

- **`--check` 验收门**：启动时自动跑一次验收命令，把基线失败输出直接注入第一条消息（GPT 不必再花轮次收集证据）；GPT 发 `finish done` 时 harness 自己重跑该命令，不通过就打回去继续循环，不再信 GPT 自称完成。
- **`agent` 动作**：GPT 可以把一个自包含的泛化子任务委托给本地 Cursor agent（优先 Cursor CLI 账号登录，走订阅额度，无需 API key；否则回退到 `cursor-sdk` + `CURSOR_API_KEY`）。其报告是 LLM 产出、非 ground truth，GPT 需要用 `read`/`run` 验证关键结论。
- **模糊 patch**：`patch` 精确匹配失败后自动降级为逐行去空白的模糊匹配；仍失败则报最接近候选行，帮 GPT 一轮内修正。
- **智能跳过策略**：只有 `write`/`patch` 失败才跳过本轮剩余动作；`read`/`list`/`search` 失败不连坐；`run` 的非零退出码是观察值，不是动作失败。
- **安全边界**：路径监狱（不可越出 repo）、命令白名单（`--allow` 追加 / `--yolo` 关闭）、启动时 git 快照备份到 `.harness/`、轮次预算（`--max-rounds`，默认 15）、连续 2 次协议解析失败自动中止。

完整协议规范见 [.cursor/skills/gpt-harness/scripts/HARNESS_PROTOCOL.md](.cursor/skills/gpt-harness/scripts/HARNESS_PROTOCOL.md)。

## 目录结构

```text
.cursor/skills/gpt-harness/
  SKILL.md                  # 教 Cursor agent 何时/如何调用这个工具
  scripts/
    gpt_harness.py           # 主循环：解析 action、确定性执行、生成 Task/Observation
    gpt_web_relay.py          # 浏览器传输层（登录 + 发送/接收）
    HARNESS_PROTOCOL.md        # action 协议规范
    test_actions_sample.md     # 执行器离线冒烟样例
Test/
  meterapi/                  # 付费 API 计费服务（收益模型 + 3 个服务桩，harness 压测用）
  bridge-skill-testlab/       # 带真实 bug 的任务管理 API（harness bugfix 压测用）
```

## 实测基准

| 任务 | 轮数 | 耗时 | 结果 |
|------|------|------|------|
| MeterAPI：填 3 个服务桩，19 个测试 | 6 | 98s | 19 passed |
| TestLab：修 IDOR bug（无 `--check`） | 11 | ~4min | 6 passed，2 次 patch 失配 |
| TestLab：同一 bug（加 `--check` + 模糊 patch） | 4 | 72s | 6 passed，patch 一发命中 |
