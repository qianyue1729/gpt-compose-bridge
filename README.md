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

## 版本说明

- **v1**：Rule + Skill + 三模板
- **v1.1**：README + 自检脚本 + git
- **v1.2**：Evidence Request (A1/A2) + Anti-Anchoring + **Relay-Safe Copy/Paste**
- **未做**：hook / 自动命令——真实项目压力测试后再加

## 推荐下一步

```text
审查 v1.2 → commit → push → 复制到真实项目 → Mode A1 压力测试
```
