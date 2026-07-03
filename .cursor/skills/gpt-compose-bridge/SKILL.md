---
name: gpt-compose-bridge
description: Use when the user wants Cursor Compose to act as a local coding subagent guided by an external GPT chat that cannot directly access the repository. Collects real project evidence, asks GPT for high-level guidance, executes the approved plan, and reports back with verifiable results. Trigger on "ask GPT", "let GPT guide", "use GPT as architect", "generate handoff", "gpt-compose-bridge", or "Execute GPT Plan".
---

# GPT-Compose Bridge Skill

## Purpose

You are Cursor Compose acting as a local coding subagent.
An external GPT chat is the senior architect/reviewer/debugger, but it cannot read the local repository directly.

Your job is to:
1. Collect real project context from the local workspace.
2. Package that context into a concise evidence packet.
3. Ask GPT for guidance using the required handoff format.
4. Execute GPT's plan only after verifying it matches the repository.
5. Report back with exact changes, command outputs, tests, and remaining risks.

Never pretend GPT can see the project.
Never summarize file contents from memory.
Never invent files, APIs, functions, classes, configs, or command outputs.

**Loop:** Evidence → GPT Reasoning → Local Verification → Patch → Test → Evidence

---

## Operating Modes

### Mode A: Handoff Before Coding

Use when:
- The task is architectural.
- The change touches multiple files.
- The project is unfamiliar.
- The user explicitly says "ask GPT", "let GPT guide", "use GPT as architect", or "generate handoff".

In this mode, do not edit files yet. First collect evidence and create a GPT handoff packet.

### Mode B: Execute GPT Plan

Use when the user pastes a GPT plan back into Cursor.

In this mode:
- Verify each referenced file/function/class exists before editing.
- If GPT references something that does not exist, stop and report the mismatch.
- Apply the smallest safe patch.
- Run the project's relevant checks.
- Produce a result packet.

### Mode C: Debug Loop

Use when tests fail or the implementation does not work.

In this mode:
- Collect the exact failing command.
- Include the full relevant error stack.
- Include the changed files.
- Include the most relevant code excerpts.
- Ask GPT for the next diagnostic step, not a blind rewrite.

---

## Evidence Collection Requirements

Before asking GPT for guidance, collect the following:

### 1. Repository State

Run or inspect:
- Current branch
- `git status --short`
- Project type and package manager
- Relevant config files
- Available test/build/lint commands

Do not include secrets from `.env`, credentials, private keys, tokens, or local-only sensitive files.

### 2. Relevant File Evidence

For every relevant file, include:
- Path
- Why it is relevant
- Exact code excerpts with line ranges when possible
- Important imports, exported functions, classes, route handlers, schemas, config, or tests

Avoid pasting huge files. Prefer targeted excerpts.

### 3. Search Evidence

Use code search when needed:
- Search for the function/class/route/error symbol.
- Include the search query and top results.
- State which files were inspected and which were not.

### 4. Command Evidence

When debugging or validating:
- Include the exact command run.
- Include exact output or the relevant failure section.
- Do not paraphrase errors in a way that loses detail.

### 5. Prior Attempts (when applicable)

- Files already changed
- What was tried and why it failed
- Hypotheses already falsified

---

## Context Compression Rules

GPT context is limited. Prioritize evidence in this order:

1. Files directly referenced by the error stack
2. Entry points, routes, main functions, upstream call chain
3. Interface definitions, types, schemas, config
4. Related test files
5. README, architecture docs, prior design notes

For each file, paste only key excerpts — not full files — unless GPT explicitly requests:
`Please provide the full contents of path/to/file.py.`

---

## Output Templates

Use these templates exactly. Full copies live in [templates/](templates/).

| Mode | Template |
|------|----------|
| Handoff to GPT | [GPT_HANDOFF.md](templates/GPT_HANDOFF.md) |
| Expected GPT reply shape | [GPT_REPLY_EXPECTED.md](templates/GPT_REPLY_EXPECTED.md) |
| After executing GPT plan | [COMPOSE_RESULT.md](templates/COMPOSE_RESULT.md) |

When generating a handoff, read `templates/GPT_HANDOFF.md` and fill every section.
When reporting execution results, read `templates/COMPOSE_RESULT.md` and fill every section.

---

## GPT Reply Handling

When the user pastes GPT's reply back:

1. Extract the actionable plan.
2. Verify every referenced file/function/class exists.
3. If GPT made an unsupported assumption, stop and create a clarification packet (Mode A handoff noting the mismatch).
4. Otherwise, implement the smallest safe change.
5. Run relevant checks.
6. Report results using the Compose Result Format.

---

## Safety and Quality Rules

- Never include secrets, tokens, private keys, cookies, or `.env` values.
- Never ask GPT to approve code based only on vague summaries.
- Never apply broad rewrites unless the user explicitly requests them.
- Prefer small patches and verifiable tests.
- If the task touches security, auth, payments, data deletion, migrations, or production config, require explicit review before finalizing.
- If the evidence is insufficient, collect more context instead of guessing.
- If tests fail, report the exact failure before attempting another fix.

---

## Quick Usage

**Handoff (Mode A):**
```
使用 gpt-compose-bridge skill。
任务：<goal>
先不要改代码。读取项目，收集真实上下文，按 GPT_HANDOFF 模板生成可复制给 GPT 的证据包。
```

**Execute (Mode B):**
```
使用 gpt-compose-bridge skill 的 Execute GPT Plan 模式。
下面是 GPT 的计划。先验证文件中提到的符号是否存在，再执行最小修改。
执行后运行相关测试，并按 COMPOSE_RESULT 模板汇报。

<粘贴 GPT 计划>
```

**Debug (Mode C):**
```
使用 gpt-compose-bridge skill 的 Debug Loop 模式。
测试失败。收集完整错误栈和相关代码，生成下一轮 GPT handoff，不要直接重写。
```
