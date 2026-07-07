# GPT-Compose Bridge

Cursor Compose 作为本地取证/执行 subagent，外部 GPT 作为上级架构师/审稿人。GPT 无法直接读取仓库；用户**只负责整段复制粘贴**，不在中间整理、裁剪或改写。

**v1.2 主题：** `Evidence Request + Anti-Anchoring + Relay-Safe Copy/Paste`

```
COMPOSE_TO_GPT → 用户原样复制 → GPT → GPT_TO_COMPOSE → 用户原样复制 → Compose → COMPOSE_RESULT
```

## Relay-Safe Copy/Paste Workflow

用户不编辑桥接消息。只做搬运：

```text
1. Compose 输出完整 COMPOSE_TO_GPT
2. 用户整段复制到 GPT
3. GPT 输出完整 GPT_TO_COMPOSE
4. 用户整段复制回 Compose
5. Compose 本地验证、执行，输出完整 COMPOSE_RESULT
6. （可选）用户整段复制 COMPOSE_RESULT 回 GPT 继续审查或 Debug
```

三条硬规则：

- **自包含**：每条消息独立可读，不依赖「见上文」
- **可原样转发**：从标题到 `Copy/Paste Boundary` 整段复制
- **事实与假设分离**：Facts 在 5–6 节，Hypotheses 在 9 节且 optional

消息类型：

| 类型 | 标题示例 | 方向 |
|------|----------|------|
| `COMPOSE_TO_GPT` | `# COMPOSE_TO_GPT: GPT-Compose Handoff` | Compose → GPT |
| `GPT_TO_COMPOSE` | `# GPT_TO_COMPOSE: Evidence Request` | GPT → Compose |
| `COMPOSE_RESULT` | `# COMPOSE_RESULT: Execution Result` | Compose → 用户/GPT |

## 适合什么场景

- 复杂架构、多文件改动、大项目上下文不足
- 希望 GPT **主动要证据**（Mode A1/A2）
- 希望 Compose **不带偏** GPT（Anti-Anchoring）
- 希望**零整理**手动桥接（Relay-Safe）

## 目录结构

```
.cursor/
  rules/gpt-compose-bridge.mdc
  skills/gpt-compose-bridge/
    SKILL.md
    templates/
      GPT_HANDOFF.md          # COMPOSE_TO_GPT 模板
      GPT_REPLY_EXPECTED.md   # GPT_TO_COMPOSE 模板
      COMPOSE_RESULT.md       # COMPOSE_RESULT 模板
scripts/check_bridge.ps1
```

## 模式一览

| 模式 | Compose 输出 | 用户复制给 | GPT 应回复 |
|------|--------------|------------|------------|
| **A1** | `COMPOSE_TO_GPT` | GPT | `GPT_TO_COMPOSE: Evidence Request` |
| **A2** | `COMPOSE_TO_GPT` | GPT | `GPT_TO_COMPOSE: Diagnosis and Plan` |
| **B** | 读入 `GPT_TO_COMPOSE` | — | — |
| **B 完成** | `COMPOSE_RESULT` | GPT（可选） | 审查/下一轮 |
| **C** | `COMPOSE_TO_GPT`（失败事实） | GPT | Evidence Request 或 Diagnosis |

## 小项目 vs 大项目

**小项目：** 单轮 `COMPOSE_TO_GPT` → `GPT_TO_COMPOSE: Diagnosis and Plan` → Mode B

**大项目：** A1 → Evidence Request → A2 → Diagnosis and Plan → Mode B →（失败）Mode C

## Anti-Anchoring

| 规则 | 说明 |
|------|------|
| Facts vs Hypotheses | 5–6 节只放事实；9 节放假设（may be wrong） |
| In scope because | 只说明为何纳入范围，不是根因 |
| Not Yet Inspected | 列出未读但可能相关的路径 |
| Unable To Collect | 想查但失败的内容及原因 |
| Competing diagnoses | GPT 复杂问题需多诊断对比 |

## 示例 Prompt

### Cursor — 大项目 Mode A1

```
使用 gpt-compose-bridge skill 的 Mode A1。
这是大项目/不熟悉项目。
请只做初步取证，不要给实现建议。
输出完整 COMPOSE_TO_GPT，供我原封不动复制给外部 GPT。
```

### ChatGPT — 收到 COMPOSE_TO_GPT 后

```
你是外部 GPT。下面是我从 Cursor Compose 原封不动复制来的 COMPOSE_TO_GPT。
请严格按 GPT_TO_COMPOSE 格式回复。
如果证据不足，回复 GPT_TO_COMPOSE: Evidence Request。
如果证据足够，回复 GPT_TO_COMPOSE: Diagnosis and Plan。
不要要求我手动整理信息。
包含 Copy/Paste Boundary 节。

[整段 COMPOSE_TO_GPT]
```

### Cursor — Mode B

```
使用 gpt-compose-bridge skill，Mode B。
下面是我原封不动复制来的 GPT_TO_COMPOSE: Diagnosis and Plan。
先本地验证，再最小改动，输出完整 COMPOSE_RESULT。

[整段 GPT_TO_COMPOSE]
```

## 结构自检

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check_bridge.ps1
```

## 自动化 Relay（实验性）：`scripts/gpt_web_relay.py`

把「你手动在 Cursor 和 ChatGPT 网页之间搬运」压缩为一次复制 + 一次粘贴。脚本用 Playwright 驱动 chatgpt.com，登录状态持久化在本地 profile 中。

```powershell
# 依赖（本机已有 playwright + pyperclip 则跳过）
pip install playwright pyperclip

# 第一次：打开浏览器手动登录 ChatGPT（仅需一次，会话保存在 scripts/.chatgpt-profile）
python scripts/gpt_web_relay.py login

# 推荐：剪贴板监听模式
python scripts/gpt_web_relay.py watch
```

`watch` 模式下的完整循环：

```text
1. Cursor Compose 输出 COMPOSE_TO_GPT → 你按 Ctrl+C 整段复制
2. 脚本检测到剪贴板 → 自动发给网页 GPT → 等回复流式结束 → 回复放回剪贴板
3. 你在 Cursor 按 Ctrl+V 粘贴 GPT_TO_COMPOSE → Compose 继续执行
```

单发模式（从文件收发）：

```powershell
python scripts/gpt_web_relay.py send --in handoff.md --out reply.md --new-chat
```

注意事项：

- 浏览器**有头运行**；遇到 Cloudflare 验证/重新登录时在窗口里手动处理即可，脚本会等待
- `scripts/.chatgpt-profile/` 含登录凭据，已加入 `.gitignore`，**不要提交**
- 自动化网页 UI 可能与 OpenAI 使用条款冲突，且 UI 改版会导致选择器失效；合规且稳定的替代方案是 OpenAI API

## Harness v2a（实验性）：`scripts/gpt_harness.py`

Codex 式 agent 循环——**网页 GPT 是唯一大脑，本地执行完全由代码完成**（不再依赖弱模型执行）。协议规范见 [scripts/HARNESS_PROTOCOL.md](scripts/HARNESS_PROTOCOL.md)。

```text
harness 发 Task 包 → GPT 回 action 块（read/search/run/write/patch）
→ harness 确定性执行 → 回传 Observation → 循环 → GPT 发 finish 结束
```

```powershell
# 全自动循环（先跑过 gpt_web_relay.py login）
python scripts/gpt_harness.py run --goal "修复 pytest 失败" --repo Test\bridge-skill-testlab

# 离线验证执行器（不需要浏览器）
python scripts/gpt_harness.py test-exec --actions scripts/test_actions_sample.md --repo .
```

安全边界：路径监狱（不可越出 repo）、命令白名单（`--allow` 追加 / `--yolo` 关闭）、
启动时 git 快照备份到 `.harness/`、轮次预算（`--max-rounds`，默认 15）、连续 2 次协议解析失败自动中止。

## v1.3：弱执行器模式（Guided Micro-Step Execution）

设计目标：**本地只有较弱的 Compose 模型时，由网页 GPT 做全部推理和细粒度控制，把组合性能拉到接近高端模型。**

| 机制 | 解决什么问题 |
|------|--------------|
| **Session Header** | 网页 GPT 丢上下文/换新对话时，任一条消息都能让新 GPT 接管；被否定的假设不会复活 |
| **Micro-Step 计划** | GPT 的每一步 = 一个动作 + 文件 + 精确改动 + Check 命令 + 期望输出；弱模型照抄即可，无发挥空间 |
| **逐步执行 + 逐步验证** | Compose 严格按序执行，每步跑 Check；失败立即停，禁止自行「创造性修复」 |
| **Per-Step 结果表 + Diff** | COMPOSE_RESULT 附逐步结果和真实 `git diff`，GPT 可逐行审查弱模型的改动 |
| **升级规则** | 同一 Check 连续 2 轮修复失败 → 下一轮 Handoff 必须附完整尝试史，要求 GPT 重新诊断而非再发补丁 |
| **Pre-Relay 自检** | Compose 发出任何 relay 消息前核对模板完整性，弱模型漏节可被自己拦下 |

分工原则：**GPT 是大脑，Compose 是手。** 判断力全部上移，执行完全机械化。

## 版本说明

- **v1**：Rule + Skill + 三模板
- **v1.1**：README + 自检脚本 + git
- **v1.2**：Evidence Request (A1/A2) + Anti-Anchoring + **Relay-Safe Copy/Paste**
- **v1.3**：**Session Continuity + Guided Micro-Step Execution**（弱执行器模式）
- **未做**：hook / 自动命令——真实项目压力测试后再加

## 推荐下一步

```text
审查 v1.3 → commit → push → 用弱模型跑一轮 TestLab（list 过滤 bug）验证 micro-step 协议
```
