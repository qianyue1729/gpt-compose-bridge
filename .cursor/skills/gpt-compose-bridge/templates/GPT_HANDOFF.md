# COMPOSE_TO_GPT: GPT-Compose Handoff

## Relay Instruction
You are the external GPT. The user copied this message verbatim from Cursor Compose.
You cannot access the repository directly.
Use only the evidence in this message. This message is self-contained: even in a brand-new chat, the Session Header below gives you everything needed to take over.
The local executor may be a weaker model: your plans must use micro-steps with per-step checks (see section 11).
If evidence is insufficient, return a `GPT_TO_COMPOSE: Evidence Request`.
If evidence is sufficient, return a `GPT_TO_COMPOSE: Diagnosis and Plan`.
Do not ask the user to manually interpret or summarize anything.

## Session Header
- Task: <one-line goal, stable across rounds>
- Round: <n>
- Phase: <A1 | A2 | C>
- Executor profile: <e.g. "local Compose model, follow micro-steps strictly">
- History digest (facts only, max 5 bullets):
  - <round k: what was collected / decided / changed / failed>
  - <rejected hypotheses stay listed here so they are not reintroduced>

## 1. User Goal
<Restate the user's actual goal.>

## 2. Current Task Stage
<design | implementation plan | debug | review | test repair | refactor>

## 3. Repository Facts
- Language:
- Framework:
- Package manager:
- Main commands:
- Current branch:
- Git status summary:

## 4. Task Type and Evidence Mode
- Task type: <bug fix | new feature | refactor | review | performance | other>
- Evidence mode: <A1 Evidence Request Setup | A2 Evidence Delivery | single-round handoff | Mode C debug handoff>
- GPT reply requested: <GPT_TO_COMPOSE Evidence Request | GPT_TO_COMPOSE Diagnosis and Plan>

## 5. Facts: Files and Evidence

Facts only. No root-cause claims. No implementation suggestions.

### File: path/to/file.ext
In scope because:
- <why this file was included — not a root-cause judgment>

Evidence:
```<language>
<exact excerpt with line context when possible>
```

## 6. Facts: Commands Run

```bash
<command>
```

Output:

```text
<exact relevant output>
```

## 7. Not Yet Inspected
- <path, directory, test suite, or doc not yet read — and why it may matter>

## 8. Unable To Collect
- <evidence wanted but not obtained>
  - Reason: <file missing | permission denied | command failed | timeout | etc.>

## 9. Compose Hypotheses

Optional. May be wrong. GPT may ignore or explicitly reject these.

- (hypothesis, confidence: low|medium|high) <statement>

## 10. Known Constraints
- <constraint>

## 11. What I Need From GPT

Reply with a complete `GPT_TO_COMPOSE` message that the user can copy verbatim back to Cursor Compose.

### If `GPT_TO_COMPOSE Evidence Request` (Mode A1)
Return only `# GPT_TO_COMPOSE: Evidence Request`.
List exact P0/P1/P2 files, globs, and commands.
Do not give a final implementation plan yet.

### If `GPT_TO_COMPOSE Diagnosis and Plan` (Mode A2 or single-round)
Return only `# GPT_TO_COMPOSE: Diagnosis and Plan`.
Independently evaluate the facts. You may reject Compose Hypotheses.
For complex issues, include competing diagnoses before recommending one.
Write the plan as micro-steps: one step = one edit or command, with File, Exact change, Check command, and Expected output. The executor will follow them literally and will not improvise.

Do not assume access to files not shown above.
Do not invent APIs or file contents.
If evidence is still insufficient, return Evidence Request instead of guessing.

## 12. Copy/Paste Boundary

The entire message above — from `# COMPOSE_TO_GPT` through this section — is intended to be copied verbatim into the external GPT chat.
Do not copy anything outside this message block.
