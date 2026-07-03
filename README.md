# GPT-Compose Bridge v1

Cursor Compose 作为本地取证/执行 subagent，外部 GPT（ChatGPT 等）作为上级架构师/审稿人。GPT 无法直接读取仓库，因此 Compose 必须先收集真实证据，再交给 GPT 推理，最后在本地验证并执行。

```
Evidence → GPT Reasoning → Local Verification → Patch → Test → Evidence
```

## 适合什么场景

- 复杂架构决策、多文件改动，希望 GPT 做高层推理
- Debug 需要强推理，但 GPT 缺少项目上下文
- 希望 Compose 不编造文件/API/测试结果，只基于证据行动

## 目录结构

```
.cursor/
  rules/
    gpt-compose-bridge.mdc          # 常驻规则：桥接安全原则
  skills/
    gpt-compose-bridge/
      SKILL.md                      # 主 Skill：Mode A / B / C
      templates/
        GPT_HANDOFF.md              # Compose → GPT 证据包
        GPT_REPLY_EXPECTED.md       # GPT 应如何回复
        COMPOSE_RESULT.md           # Compose 执行后回传
scripts/
  check_bridge.ps1                  # Bridge 结构自检（可选）
```

## 三种模式

| 模式 | 何时用 | Compose 做什么 |
|------|--------|----------------|
| **Mode A** Handoff | 设计、不熟悉项目、多文件改动 | 取证，生成 Handoff，**不改代码** |
| **Mode B** Execute | 用户粘贴 GPT 计划回 Cursor | 验证符号存在 → 最小改动 → 跑检查 → 回传结果 |
| **Mode C** Debug | 测试失败、实现不对 | 收集错误栈与相关代码 → 下一轮 Handoff |

## 在 Cursor 里怎么用

### Mode A：生成证据包

```
使用 gpt-compose-bridge skill。

任务：<你的目标>

先不要改代码。读取项目，收集真实上下文，按 GPT_HANDOFF 模板生成可复制给 GPT 的证据包。
```

### 在 ChatGPT 里粘贴

```
你是上级架构师。下面是 Cursor Compose 从本地项目收集的真实证据。
请不要假设你能读取项目文件。
请基于这些证据给 Compose 一个可执行计划：
1. 诊断
2. 修改步骤
3. 涉及文件
4. 风险点
5. 验证命令
6. 如果证据不足，请明确要求 Compose 补充哪些文件或命令输出。

[粘贴 GPT-Compose Handoff]
```

### Mode B：执行 GPT 计划

```
使用 gpt-compose-bridge skill 的 Execute GPT Plan 模式。
下面是 GPT 给出的计划。先验证计划中提到的文件/函数是否真实存在，再执行最小修改。
执行后运行相关测试，并按 COMPOSE_RESULT 模板汇报。

[粘贴 GPT 计划]
```

### Mode C：Debug 循环

```
使用 gpt-compose-bridge skill 的 Debug Loop 模式。
测试失败。收集完整错误栈和相关代码，生成下一轮 GPT handoff，不要直接重写。
```

## 约束（必须遵守）

**Compose 不得：**

- 假装 GPT 能看仓库
- 从记忆概括代码，不读文件
- 编造文件、API、函数、配置或命令输出

**GPT 不得：**

- 假设能读取未在 Handoff 中出现的文件
- 引用仓库中不存在的符号（Compose 执行前会本地验证）

## 复制到其他项目

1. 将 `.cursor/rules/gpt-compose-bridge.mdc` 和 `.cursor/skills/gpt-compose-bridge/` 复制到目标项目
2. 在真实 bug / 功能 / 测试失败上跑 Mode A → GPT → Mode B（失败则 Mode C）
3. 可选：运行 `scripts/check_bridge.ps1` 确认文件齐全

## 结构自检

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check_bridge.ps1
```

## 版本说明

- **v1**：Rule + Skill + 三模板，手动桥接闭环
- **v1.1**：README + 结构自检脚本
- **未做（刻意延后）**：`/gpt-handoff` hook、自动生成 Handoff 脚本——需在真实项目上验证 v1 后再加
