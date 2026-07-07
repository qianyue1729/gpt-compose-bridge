---
name: gpt-harness
description: >-
  Run a Codex-style autonomous coding loop where a free web ChatGPT chat is
  the sole reasoning engine and a local deterministic executor performs every
  file read/write/patch/run action, plus optional delegation of generalized
  subtasks to a local Cursor agent. Use when the user asks to "run the
  harness", "let GPT fix this autonomously", "delegate this to web GPT",
  "pressure-test the bridge/harness", or wants an unattended loop that turns
  a failing test suite green without an OpenAI API key.
---

# GPT Harness

Drives one autonomous fix-it loop against a free ChatGPT web chat (no API
key) while every file operation and shell command runs locally under a
deterministic, sandboxed executor. Web GPT never sees results it didn't
request, and never touches disk directly.

```text
harness → Task packet (goal + repo facts + optional --check baseline) → web GPT
web GPT → 1-5 ```action blocks (read/list/search/run/write/patch/agent) → harness
harness → executes deterministically, sends raw Observation back → ...loop...
web GPT → finish block → (if --check set) harness verifies before accepting
```

## When to use this skill

The user wants an **unattended** agent loop driven by a **free ChatGPT
account** (not the OpenAI API, not Cursor's own agent alone) to fix a bug,
implement a spec, or otherwise turn a repo from a known-bad state to a
known-good, test-verified state.

Don't use this for tasks with no objective pass/fail signal — the loop is
strongest when paired with `--check "<test command>"`.

## One-time setup (unavoidable, do this first)

```bash
pip install playwright pyperclip
python -m playwright install chromium   # only if no system Chrome
python .cursor/skills/gpt-harness/scripts/gpt_web_relay.py login
```

The last command opens a real browser window; the user logs into
chatgpt.com once. The session is saved next to the script
(`.chatgpt-profile/`, gitignored) and reused by every future run.

## Running a task

Construct the invocation for the user (or run it yourself via the shell
tool) — always fill in a real `--goal` and, whenever the task has a runnable
check, a real `--check`:

```bash
python .cursor/skills/gpt-harness/scripts/gpt_harness.py run \
  --repo <path to the target project> \
  --new-chat \
  --check "<command that exits 0 iff the task is done, e.g. pytest -q>" \
  --goal "<what to change, the acceptance criteria, and what NOT to touch>"
```

Writing a good `--goal` (this determines run quality more than anything
else):
- State the concrete symptom or missing behavior, not just "fix the bug".
- State the acceptance criteria explicitly (usually redundant with
  `--check`, but GPT reads both).
- State what must NOT be modified (e.g. "do not modify files under tests/").

Other flags: `--max-rounds N` (default 15), `--allow "<cmd prefix>"`
(extend the run-command allowlist), `--yolo` (disable the allowlist —
avoid unless the user explicitly asks), `--agent-model <id>` (model for
delegated Cursor-agent subtasks, default `composer-2.5`).

## Verifying without a browser

Before trusting a fresh checkout's install, validate the executor offline
(no browser/login needed):

```bash
python .cursor/skills/gpt-harness/scripts/gpt_harness.py test-exec \
  --actions .cursor/skills/gpt-harness/scripts/test_actions_sample.md --repo .
```

## What the loop guarantees

- **Path jail**: every read/write/patch/list/search is confined to `--repo`.
- **Command allowlist**: `run` only executes test/lint/git-read-only prefixes
  by default (plus the `--check` command, if given); `--yolo` opts out.
- **Git snapshot**: before touching anything, the repo's HEAD and uncommitted
  diff are backed up to `.harness/backup-<timestamp>.txt` inside `--repo`.
- **Verified finish**: with `--check` set, a `finish "done"` is only
  accepted after the harness itself reruns the check and it exits 0.
- **Zero-trust execution**: web GPT never sees fabricated output — every
  observation is the literal stdout/stderr/file content, and GPT must
  request evidence via actions rather than assume it.

## Optional: delegating generalized subtasks (`agent` action)

Web GPT can emit an `{"type":"agent","prompt":"..."}` action to hand one
self-contained, fuzzy subtask (multi-file summarization, call-chain tracing,
locating where a behavior lives, mechanical multi-file edits) to a local
Cursor agent instead of spending many rounds on `read`. This needs one of:

- **Cursor CLI**, billed to the user's Cursor subscription, no API key:
  `irm 'https://cursor.com/install?win32=true' | iex` (Windows) or
  `curl https://cursor.com/install -fsS | bash` (macOS/Linux/WSL), then
  `agent login`.
- Or `pip install cursor-sdk` + a `CURSOR_API_KEY` environment variable.

Neither is required for the harness to work — without them, the `agent`
action fails gracefully and GPT falls back to `read`/`search`/`run`.

## Full protocol reference

Action-type table, message formats, and safety-boundary details:
[scripts/HARNESS_PROTOCOL.md](scripts/HARNESS_PROTOCOL.md).

## Reported benchmarks (for calibration, not a guarantee)

| Task | Rounds | Wall time | Result |
|------|--------|-----------|--------|
| Fill 3 service stubs, 19 tests | 6 | 98s | 19 passed |
| Fix an ownership-filter bug, no `--check` | 11 | ~4min | 6 passed, 2 mis-applied patches |
| Same bug, with `--check` + fuzzy patch matching | 4 | 72s | 6 passed, patch matched on the first try |
