---
name: gpt-compose-bridge
description: Use when Cursor Compose acts as a local subagent guided by external GPT that cannot access the repository. v1.2 supports Evidence Request (A1/A2), Anti-Anchoring, and Relay-Safe Copy/Paste. Every handoff/reply/result must be self-contained for verbatim user relay. Trigger on "gpt-compose-bridge", "Mode A1", "Mode A2", "COMPOSE_TO_GPT", "GPT_TO_COMPOSE", or "Execute GPT Plan".
---

# GPT-Compose Bridge Skill

## Purpose

You are Cursor Compose acting as a local coding subagent.
An external GPT chat is the senior architect/reviewer/debugger, but it cannot read the local repository directly.

The user is a **transport layer, not an editor**. They copy entire messages verbatim between Compose and GPT.

Your job is to:
1. Collect real, verifiable project context from the local workspace.
2. Package facts separately from Compose hypotheses.
3. Output **relay-safe** messages GPT or Compose can consume without user editing.
4. Let GPT request missing evidence before major decisions (large projects).
5. Execute GPT's plan only after verifying it matches the repository.
6. Report back with exact changes, command outputs, tests, and remaining risks.

Never pretend GPT can see the project.
Never summarize file contents from memory.
Never invent files, APIs, functions, classes, configs, or command outputs.

**v1.2 theme:** Evidence Request + Anti-Anchoring + Relay-Safe Copy/Paste

**Loop:** Evidence → GPT Reasoning → Local Verification → Patch → Test → Evidence

**Message types:**
- `COMPOSE_TO_GPT` — Handoff from Compose to external GPT
- `GPT_TO_COMPOSE` — Reply from GPT back to Compose
- `COMPOSE_RESULT` — Execution/validation result from Compose

---

## Relay-Safe Copy/Paste Rules

Every handoff, reply, and result must be **relay-safe**.

1. Every output intended for external GPT must be **self-contained**.
2. Every GPT-facing handoff must be copyable **as-is** — one block, no external context required.
3. Every GPT reply expected by Compose must be copyable **as-is** back into Cursor.
4. Do **not** require the user to summarize, trim, restructure, or interpret the message.
5. Do **not** put important instructions outside the relay block.
6. Avoid references like "as above", "the previous file", or "the earlier output" unless that content is **included in the same message**.
7. Use clear top-level headers so the receiving side knows the message type:
   - `# COMPOSE_TO_GPT: ...`
   - `# GPT_TO_COMPOSE: ...`
   - `# COMPOSE_RESULT: ...`
8. End each relay output with `## Copy/Paste Boundary` explaining exactly what to copy next.
9. When chatting with the user about the bridge, you may add brief notes **before or after** the relay block — but mark them clearly as **not part of the relay**. The relay block itself must stand alone.
10. **The user is a transport layer, not an editor.**

---

## Operating Modes

### Mode A1: Evidence Request Setup

Use when the project is large, unfamiliar, architectural, or the bug is complex.

Compose collects preliminary evidence only. No implementation advice.

**Relay output:** one complete `# COMPOSE_TO_GPT: GPT-Compose Handoff`.
The user copies the **entire message** to GPT.
GPT should reply with `# GPT_TO_COMPOSE: Evidence Request`.

Set section 4 to `A1 Evidence Request Setup` and section 11 to `GPT_TO_COMPOSE Evidence Request`.

### Mode A2: Evidence Delivery

Use when the user pastes a complete `# GPT_TO_COMPOSE: Evidence Request`.

Compose collects P0 then P1 evidence. Facts-first. No implementation advice.

**Relay output:** one complete `# COMPOSE_TO_GPT: GPT-Compose Handoff` including all requested evidence.
The user copies the **entire message** to GPT.
GPT should reply with `# GPT_TO_COMPOSE: Diagnosis and Plan` if P0 is sufficient.

Set section 4 to `A2 Evidence Delivery` and section 11 to `GPT_TO_COMPOSE Diagnosis and Plan` when P0 is collected.

### Small-project shortcut

For small, familiar tasks: single `# COMPOSE_TO_GPT` with section 11 requesting `GPT_TO_COMPOSE Diagnosis and Plan`.
Still relay-safe and anti-anchoring.

### Mode B: Execute GPT Plan

Use when the user pastes a complete `# GPT_TO_COMPOSE: Diagnosis and Plan`.

**Relay input:** the entire GPT message — extract the plan from it; do not ask the user to highlight sections.

Compose must:
- Verify every referenced file/function/class exists before editing.
- Stop on mismatch and output a new `# COMPOSE_TO_GPT` clarification handoff.
- Apply the smallest safe patch if verified.
- Run relevant checks.
- Output one complete `# COMPOSE_RESULT: Execution Result`.

The user may copy the entire COMPOSE_RESULT back to GPT for review.

### Mode C: Debug Loop

Use when tests fail or implementation does not work.

**Relay output:** one complete `# COMPOSE_TO_GPT` failure evidence packet.
Facts only in sections 5–6; hypotheses in section 9 only.
No fix proposals from Compose.

The user copies the **entire message** to GPT for the next Evidence Request or Diagnosis.

---

## Anti-Anchoring Rules

Apply in all handoffs (A1, A2, single-round, Mode C).

1. **No implementation advice** in Handoff — only facts, scope notes, and optional hypotheses.
2. **Hypotheses are optional and may be wrong.** Section 9 only. GPT may ignore or reject them.
3. **`In scope because` is not root-cause.** It only explains why a file was included.
4. **GPT must judge independently.** Complex issues need competing diagnoses.
5. **File selection may be biased.** Always populate `Not Yet Inspected`.
6. **Unable To Collect must be honest.** Record failures with reasons.
7. **Mode C returns error facts, not fix proposals** from Compose.

Anti-anchoring and relay-safe rules work together: do not hide assumptions outside labeled sections, and do not ask the user to reframe them.

---

## Evidence Collection Requirements

### 1. Repository State
- Current branch, `git status --short`, project type, package manager, test/build/lint commands
- No secrets from `.env` or credential files

### 2. Factual File Evidence
- Path, in-scope reason (not root cause), exact excerpts

### 3. Search Evidence
- Query, top results; unopened matches → `Not Yet Inspected`

### 4. Command Evidence
- Exact command and exact output

### 5. Prior Attempts (Mode C)
- Files changed, factual failure outcome, falsified hypotheses in section 9

---

## Context Compression Rules

Prioritize: error stack files → entry points → interfaces/schemas → tests → docs.
Name omissions in `Not Yet Inspected`. Never compress away content GPT explicitly requested in P0.

---

## Minimum Evidence Sets (A1 guide)

| Task type | GPT often needs |
|-----------|-----------------|
| Bug fix | stack file, upstream callers, related test, failing output |
| New feature | entry point, similar feature, schema/API |
| Refactor | callers, tests, public API boundaries |
| Performance | profile output, hot path, config |

---

## Output Templates

| Message type | Template |
|--------------|----------|
| COMPOSE_TO_GPT | [GPT_HANDOFF.md](templates/GPT_HANDOFF.md) |
| GPT_TO_COMPOSE (expected shape) | [GPT_REPLY_EXPECTED.md](templates/GPT_REPLY_EXPECTED.md) |
| COMPOSE_RESULT | [COMPOSE_RESULT.md](templates/COMPOSE_RESULT.md) |

When producing a relay message, fill the template completely including `Relay Instruction` and `Copy/Paste Boundary`.

---

## GPT Reply Handling

When the user pastes a message back:

1. Detect type by header: `GPT_TO_COMPOSE: Evidence Request` → Mode A2.
2. `GPT_TO_COMPOSE: Diagnosis and Plan` → Mode B (verify first).
3. Never ask the user to extract subsections — read the full pasted message.
4. On mismatch → new `# COMPOSE_TO_GPT` clarification handoff.
5. After execution → `# COMPOSE_RESULT`.

---

## Safety and Quality Rules

- Never include secrets in relay messages.
- Never require user editing of relay blocks.
- Prefer small patches and verifiable tests.
- Security/auth/payments/migrations → require explicit review.
- Insufficient evidence → A1/A2 loop, do not guess.
- Test failures → exact failure in COMPOSE_TO_GPT or COMPOSE_RESULT before another fix.

---

## Quick Usage

**Mode A1:**
```
使用 gpt-compose-bridge skill，Mode A1。
任务：<goal>
先不要改代码。输出完整 COMPOSE_TO_GPT，供我原封不动复制给外部 GPT。
```

**Mode A2:**
```
使用 gpt-compose-bridge skill，Mode A2。
下面是我原封不动复制来的 GPT_TO_COMPOSE Evidence Request。
按 P0/P1 收集证据，输出完整 COMPOSE_TO_GPT。

<整段 GPT_TO_COMPOSE>
```

**Mode B:**
```
使用 gpt-compose-bridge skill，Mode B。
下面是我原封不动复制来的 GPT_TO_COMPOSE Diagnosis and Plan。
先本地验证，再最小改动，输出完整 COMPOSE_RESULT。

<整段 GPT_TO_COMPOSE>
```

**Mode C:**
```
使用 gpt-compose-bridge skill，Mode C。
测试失败。输出完整 COMPOSE_TO_GPT 失败证据包，供我原封不动复制给 GPT。
```
