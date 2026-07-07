# Harness Protocol v2a — GPT Web ↔ Local Executor

网页 GPT 是唯一的推理引擎；harness（`gpt_harness.py`）是确定性的执行骨架。
GPT 每轮输出 **action 块**，harness 解析、执行、回传 **observation**，循环直到 `finish`。

```text
harness ──HARNESS_TO_GPT: Task──────────▶ 网页 GPT
harness ◀─action 块 × 1..5───────────────  网页 GPT
harness ──HARNESS_TO_GPT: Observation──▶ 网页 GPT
   ...循环...
harness ◀─finish 块──────────────────────  网页 GPT
```

设计原则：

1. **执行零信任 LLM**：所有动作由代码执行，输出原样回传，不经过任何模型转述。
2. **代码载荷不走 JSON**：`write`/`patch` 的代码内容用原文段（raw payload），避免 LLM 转义错误——这是网页 GPT 最常见的失败模式。
3. **协议由代码强制**：解析失败 → 打回重发；连续 2 次解析失败 → 中止。

---

## 1. Action 块格式

GPT 的回复中，每个动作是一个 ` ```action ` 围栏块。块内第一段是**单个 JSON 对象**（元数据），
代码载荷（如有）跟在 `---CONTENT---` / `---FIND---` / `---REPLACE---` 标记之后，**原文书写，不转义**。

### 无载荷动作（纯 JSON 一行）

````md
```action
{"id": "s1", "type": "run", "cmd": "pytest -q", "timeout_s": 300}
```
````

### 带载荷动作（JSON 头 + 原文段）

````md
```action
{"id": "s2", "type": "patch", "path": "app/services/task_service.py"}
---FIND---
    _ = user
    return db.query(Task).order_by(Task.id).all()
---REPLACE---
    return db.query(Task).filter(Task.owner_id == user.id).order_by(Task.id).all()
```
````

规则：

- 每轮回复**必须至少包含一个 action 块**；纯文字回复不做任何事，白白消耗一轮预算
  （连续 2 次纯文字中止；重试提示会附带完整协议摘要）。
- 每轮回复 **1–5 个 action 块**，按依赖顺序排列；**只有 `write`/`patch` 失败**才跳过
  本轮剩余动作，读操作（`read`/`list`/`search`）失败不阻塞后续。
- `id` 在一轮内唯一，observation 会按 id 回报结果。
- action 块之外可以写简短推理文字（harness 忽略，但便于人查看会话）。
- 载荷中如恰好含有 `---FIND---` 等标记文本，改用 `write` 整文件重写。
- **载荷原样落盘**：按文件最终形态书写——正常单倍行距，不要每行之间插空行，
  不要 markdown 修饰或行号前缀（实测 GPT 会犯这个错，diff 会很难看）。
- 执行器统一以 **LF** 写文件（Windows 上避免整文件 CRLF 重写污染 diff）。

## 2. Action 类型参考

| type | JSON 字段 | 载荷 | 结果 |
|------|-----------|------|------|
| `read` | `path`, 可选 `start_line`, `end_line` | 无 | 带行号的文件内容 |
| `list` | `path`（目录）, 可选 `depth`(默认2) | 无 | 目录树 |
| `search` | `pattern`(正则), 可选 `glob`, `path` | 无 | `文件:行号:行内容` 列表（上限100条） |
| `run` | `cmd`, 可选 `timeout_s`(默认300) | 无 | exit code + stdout/stderr（截断保尾部） |
| `write` | `path` | `---CONTENT---` | 创建/覆写整个文件 |
| `patch` | `path`, 可选 `count`(默认1) | `---FIND---` + `---REPLACE---` | 字符串替换；先精确匹配，失败后自动做**逐行去空白的模糊匹配**；仍不唯一则报错不改动，并附最接近候选行帮 GPT 一轮修正 |
| `agent` | `prompt`（自包含的子任务描述） | 无 | 把一个**泛化子任务**委托给本地 Cursor agent（经 Cursor SDK），回传其文字报告 |
| `finish` | `status`: `done`\|`blocked`, `summary` | 无 | 结束会话 |

说明：

- **不支持 unified diff**——LLM 生成 diff 的行号/上下文错误率高，`patch`(find/replace) 和 `write` 更可靠。
- **`agent` 委托的定位**：把「泛化的、重复的、跨多文件的」工作交给本地 Cursor agent 一次完成
  （多文件阅读+总结、调用链追踪、定位行为实现处、机械式多文件改动），替代 GPT 花多轮 read 堆上下文。
  两级分工：**web GPT 管战略推理，Cursor agent 管泛化执行，确定性执行器管精确操作**。
  注意：agent 的报告是 LLM 产出，**不是 ground truth**——GPT 必须用 `read`/`run` 验证其关键结论后再依赖。
  双通道认证：**优先 Cursor CLI**（`agent login` 浏览器账号登录，走 Cursor 订阅额度，无需 API key），
  CLI 不可用时降级到 Python SDK（需要 `CURSOR_API_KEY`）；两者都缺失时该动作失败并提示 GPT
  改用基础动作（读操作失败不阻塞本轮后续动作）。模型用 `--agent-model` 指定（默认 `composer-2.5`）。
  CLI 以 `--trust` 运行（信任本仓库）但不加 `--force`（agent 可改文件、不可任意执行 shell）。
  被委托的 agent 拥有仓库完整读写权限（不受路径监狱约束）；启动时的 git 快照是回滚保障。
- `patch` 的 FIND 出现 0 次或多于 `count` 次时**不做任何修改**，错误回传给 GPT 自行修正。
- **`run` 的非零退出码是观察值，不是动作失败**：测试跑挂（如 `pytest` exit 1）照常回传
  输出、不跳过本轮后续动作；只有命令被白名单拒绝、超时或无法启动才算 FAIL。
  observation 中 run 的状态直接显示 `exit N`。
- `read` 路径不存在时，错误信息附带**最近存在目录的内容清单**，帮 GPT 一轮内修正路径。

## 3. Harness → GPT 消息

### Task（第 0 轮，会话开场）

包含：目标、自动收集的仓库事实（分支、`git status`、顶层目录树）、本协议摘要、轮次预算。

配置了 `--check "<验收命令>"` 时，harness 启动即运行一次该命令，把**基线输出**直接注入
Task 包（GPT 无需再花轮次收集失败现场），并声明 finish 验收门（见下）。

### Finish 验收门（`--check`）

GPT 发 `finish` status=`done` 时，harness **自己重跑验收命令**：
- exit 0 → 接受 finish，正常结束
- 非零 → 回发 `HARNESS_TO_GPT: Finish Rejected`（附实际输出），循环继续
- status=`blocked` 不做验收，直接接受（GPT 声明卡死）

验收命令自动加入 `run` 白名单，GPT 中途也可以自己跑。

### Observation（每轮）

```md
# HARNESS_TO_GPT: Observation

## Session
- Task: <目标>
- Round: <n> / <budget>

## Results
### s1 · run `pytest -q` · exit 1
```text
<输出，超限截断保尾部>
```
### s2 · skipped — 前序动作失败

## Protocol Errors
- <解析/校验错误，如有>

Reply with 1-5 ```action blocks, or a finish block.
```

## 4. 安全边界

| 机制 | 默认 |
|------|------|
| 路径监狱 | 所有 `read/write/patch/list/search` 限制在仓库根内（resolve 后前缀校验） |
| 命令白名单 | `run` 仅允许前缀：pytest / python -m pytest / python -m py_compile / git status / git diff / git log / git show / pip list 等；`--allow "<prefix>"` 追加，`--yolo` 关闭 |
| 会话快照 | 启动时记录 `git rev-parse HEAD` 并把未提交 diff 备份到 `.harness/backup-<ts>.patch` |
| 轮次预算 | 默认 15 轮（`--max-rounds`），耗尽即中止并输出报告 |
| 输出截断 | 单动作输出上限 8 KB（保头 1 KB + 尾部） |
| 解析失败 | 回传协议错误提示；连续 2 次失败中止 |
| 未登录检测 | relay 检测到 chatgpt.com 匿名限流弹窗（`modal-no-auth-rate-limit`）时立即报 `NotLoggedInError` 并提示先跑 `gpt_web_relay.py login`，不再裸 Traceback |
| relay 异常 | 循环内任何 relay 异常 → 记录到 `.harness/session.json` 后干净退出，本地文件不受影响 |

## 5. 循环生命周期

```text
1. 启动：备份 diff → 收集仓库事实 → 发 Task 包
2. 每轮：解析 action 块
   ├─ 有 finish → 落盘报告，结束
   ├─ 有动作 → 顺序执行（失败则跳过其余）→ 发 Observation
   └─ 解析失败 → 发 Protocol Error 提示（计一轮）
3. 终止条件：finish / 轮次耗尽 / 连续解析失败 / Ctrl+C
4. 会话状态持久化于 .harness/session.json（round、动作史、错误计数）
```

## 6. 三层分工

- **网页 GPT**：唯一的战略推理引擎——诊断、规划、决策。
- **Cursor agent**（`agent` 动作）：泛化子执行器，处理「模糊、重复、跨多文件」的工作，
  一次调用替代原本需要多轮 read 才能堆起来的上下文。
- **确定性执行器**（本协议其余动作）：精确操作，输出原样回传，不经任何模型转述——这是
  唯一的事实来源；`agent` 的报告只是加速证据收集的辅助，不能替代它。
