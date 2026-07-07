# COMPOSE_RESULT: Execution Result

## Relay Instruction
This result was produced by Cursor Compose after executing or validating a GPT_TO_COMPOSE plan.
The user may copy this entire result back to GPT for review.
Do not ask the user to summarize or trim this message.

## Session Header
- Task: <one-line goal>
- Round: <n>
- Phase: result-review
- History digest (facts only, max 5 bullets):
  - <round k: outcome>

## 1. Summary
<What changed and why, or what was verified without changes.>

## 2. Per-Step Execution
| Step | Action | Check | Result |
|------|--------|-------|--------|
| 1 | <action> | `<command>` | <pass / fail — exact output digest> |
| 2 | <action> | `<command>` | <pass / fail> |

<If execution stopped early, state at which step and why.>

## 3. Diff

```diff
<actual `git diff` output of all changes, or "no changes — verification-only run">
```

## 4. Local Verification Performed
- `<symbol/file>` — <exists | missing | mismatch>; <detail>

## 5. Final Validation

```bash
<command>
```

Result:

```text
<exact output>
```

## 6. Remaining Issues
- <issue or "none known">

## 7. Next Recommended GPT Question
<If needed, state what the next COMPOSE_TO_GPT or follow-up question should cover.>

## 8. Copy/Paste Boundary

The user may copy this entire COMPOSE_RESULT — from the title through this section — back to GPT if further review or debugging is needed.
Do not copy anything outside this message block.
