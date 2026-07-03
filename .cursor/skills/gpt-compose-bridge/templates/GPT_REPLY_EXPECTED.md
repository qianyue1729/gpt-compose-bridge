# GPT Reply Templates (Relay-Safe)

Every GPT reply must be a single self-contained message the user copies verbatim into Cursor Compose.
Use the exact headers `GPT_TO_COMPOSE: Evidence Request` or `GPT_TO_COMPOSE: Diagnosis and Plan`.

Compose Hypotheses may be wrong. File selection may be biased. Evaluate independently.

---

## Template 1: Evidence Request

Use when evidence is insufficient or the Handoff requests `GPT_TO_COMPOSE Evidence Request`.

```md
# GPT_TO_COMPOSE: Evidence Request

## Relay Instruction
You are Cursor Compose. The user copied this message verbatim from the external GPT.
Do not modify files yet.
Collect the requested evidence and return a new COMPOSE_TO_GPT handoff.

## 1. Why Evidence Is Insufficient
<What is missing and why it blocks a reliable diagnosis or plan.>

## 2. P0 Evidence Needed
- <must-have file, glob, command output, or artifact>

## 3. P1 Evidence Needed
- <important but not blocking>

## 4. P2 Evidence Needed
- <nice-to-have context>

## 5. Commands To Run
```bash
<exact command Compose should run>
```

## 6. Files or Globs To Inspect
- `path/to/file.ext`
- `src/feature/**/*.ts`

## 7. What Not To Do Yet
- Do not implement until P0 evidence is collected.
- Do not assume <specific unverified claim>.

## 8. Copy/Paste Boundary
After collecting the requested evidence, output a complete `# COMPOSE_TO_GPT: GPT-Compose Handoff` message that the user can copy verbatim back to GPT.
Do not ask the user to summarize or trim anything.
```

---

## Template 2: Diagnosis and Plan

Use only when evidence is sufficient for a reliable judgment.

```md
# GPT_TO_COMPOSE: Diagnosis and Plan

## Relay Instruction
You are Cursor Compose. The user copied this message verbatim from the external GPT.
Before editing, verify every referenced file, symbol, command, and assumption locally.
If anything does not exist or conflicts with the repository, stop and return a COMPOSE_TO_GPT clarification handoff.
If verified, apply the smallest safe patch and run validation.

## 1. Diagnosis
<Primary judgment based on facts in the Handoff.>

## 2. Competing Diagnoses Considered
- **Primary:** <diagnosis> — supported by <facts>; weakened by <gaps>
- **Alternative 1:** <diagnosis> — supported by <facts>; weakened by <gaps>
- **Alternative 2:** <diagnosis> — supported by <facts>; weakened by <gaps>
- **Compose Hypothesis review:** <accept | reject | inconclusive> — <reason>

## 3. Implementation Plan
1. <Step 1 — specific file and change>
2. <Step 2 — specific file and change>

## 4. Files Likely to Change
- `path/to/file.ext` — <what to change and why>

## 5. Local Verification Required Before Editing
- Verify exists: `path/to/file.ext` — `<symbol or function>`
- Verify exists: `<another check>`
- If any check fails: stop and return COMPOSE_TO_GPT with mismatch details.

## 6. Risks and Missing Evidence
- <risk or remaining assumption>

## 7. Validation Commands
```bash
<command to run after implementation>
```

## 8. Constraints for Compose
- Apply the smallest safe patch.
- Verify every referenced symbol exists before editing.
- Do not assume APIs or files not shown in the evidence packet.

## 9. Copy/Paste Boundary
This entire GPT_TO_COMPOSE message — from the title through this section — is intended to be copied verbatim into Cursor Compose.
Do not copy anything outside this message block.
```
