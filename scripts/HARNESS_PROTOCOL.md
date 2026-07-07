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

- 每轮回复 **1–5 个 action 块**，按依赖顺序排列；前面的失败后，后面的自动跳过。
- `id` 在一轮内唯一，observation 会按 id 回报结果。
- action 块之外可以写简短推理文字（harness 忽略，但便于人查看会话）。
- 载荷中如恰好含有 `---FIND---` 等标记文本，改用 `write` 整文件重写。

## 2. Action 类型参考

| type | JSON 字段 | 载荷 | 结果 |
|------|-----------|------|------|
| `read` | `path`, 可选 `start_line`, `end_line` | 无 | 带行号的文件内容 |
| `list` | `path`（目录）, 可选 `depth`(默认2) | 无 | 目录树 |
| `search` | `pattern`(正则), 可选 `glob`, `path` | 无 | `文件:行号:行内容` 列表（上限100条） |
| `run` | `cmd`, 可选 `timeout_s`(默认300) | 无 | exit code + stdout/stderr（截断保尾部） |
| `write` | `path` | `---CONTENT---` | 创建/覆写整个文件 |
| `patch` | `path`, 可选 `count`(默认1) | `---FIND---` + `---REPLACE---` | 精确字符串替换；FIND 必须恰好出现 `count` 次，否则报错不改动 |
| `finish` | `status`: `done`\|`blocked`, `summary` | 无 | 结束会话 |

说明：

- **不支持 unified diff**——LLM 生成 diff 的行号/上下文错误率高，`patch`(find/replace) 和 `write` 更可靠。
- `patch` 的 FIND 出现 0 次或多于 `count` 次时**不做任何修改**，错误回传给 GPT 自行修正。

## 3. Harness → GPT 消息

### Task（第 0 轮，会话开场）

包含：目标、自动收集的仓库事实（分支、`git status`、顶层目录树）、本协议摘要、轮次预算。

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

## 6. 与 v1.3 Bridge 的关系

- v1.3 的 micro-step 合同（Action/File/Exact change/Check/Expected）≈ 本协议 action 块的提示词版。
- harness 模式下 Compose 退出主循环；确定性执行由代码完成，模糊判断全部上移给 GPT。
- 手动 relay（COMPOSE_TO_GPT / GPT_TO_COMPOSE）仍可独立使用，两套并存互不影响。
