# GPT Reply Templates (Relay-Safe)

Every GPT reply must be a single self-contained message the user copies verbatim into Cursor Compose.
Use the exact headers `GPT_TO_COMPOSE: Evidence Request` or `GPT_TO_COMPOSE: Diagnosis and Plan`.
Echo the Session Header from the incoming handoff, incrementing the Round.

Compose Hypotheses may be wrong. File selection may be biased. Evaluate independently.
The executor may be a weaker model: plans must be micro-steps it can follow literally.

---

## Template 1: Evidence Request

Use when evidence is insufficient or the Handoff requests `GPT_TO_COMPOSE Evidence Request`.

```md
# GPT_TO_COMPOSE: Evidence Request

## Relay Instruction
You are Cursor Compose. The user copied this message verbatim from the external GPT.
Do not modify files yet.
Collect the requested evidence and return a new COMPOSE_TO_GPT handoff.

## Session Header
- Task: <one-line goal>
- Round: <n>
- Phase: A2 requested
- History digest (facts only, max 5 bullets):
  - <round k: outcome>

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
If verified, execute the micro-steps strictly in order. Run each step's Check before the next step. Do not reorder, merge, skip, improvise, or add cleanup. On any Check failure, stop and return a Mode C COMPOSE_TO_GPT naming the failed step.

## Session Header
- Task: <one-line goal>
- Round: <n>
- Phase: B requested
- History digest (facts only, max 5 bullets):
  - <round k: outcome>

## 1. Diagnosis
<Primary judgment based on facts in the Handoff.>

## 2. Competing Diagnoses Considered
- **Primary:** <diagnosis> — supported by <facts>; weakened by <gaps>
- **Alternative 1:** <diagnosis> — supported by <facts>; weakened by <gaps>
- **Compose Hypothesis review:** <accept | reject | inconclusive> — <reason>

## 3. Implementation Plan (micro-steps)

### Step 1
- Action: <one edit or one command>
- File: `path/to/file.ext`
- Exact change: <quote the intended code or exact command — no "fix appropriately">
- Check: `<command>`
- Expected: <exact expected output or observable state>

### Step 2
- Action: <...>
- File: <...>
- Exact change: <...>
- Check: <...>
- Expected: <...>

## 4. Files Likely to Change
- `path/to/file.ext` — <what changes and why>

## 5. Local Verification Required Before Editing
- Verify exists: `path/to/file.ext` — `<symbol or function>`
- If any check fails: stop and return COMPOSE_TO_GPT with mismatch details.

## 6. Risks and Missing Evidence
- <risk or remaining assumption>

## 7. Final Validation Commands
```bash
<full-suite command to run after all steps>
```

## 8. Constraints for Compose
- Execute micro-steps in order; one step at a time; check after each.
- No improvisation, no extra refactors, no plan deviation.
- Do not assume APIs or files not shown in the evidence packet.
- COMPOSE_RESULT must include per-step outcomes and the actual git diff.

## 9. Copy/Paste Boundary
This entire GPT_TO_COMPOSE message — from the title through this section — is intended to be copied verbatim into Cursor Compose.
Do not copy anything outside this message block.
```
