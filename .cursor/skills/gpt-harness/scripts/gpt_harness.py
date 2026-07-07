"""GPT Harness v2a - Codex-style agent loop driven by web ChatGPT.

Web GPT is the only reasoning engine. This harness deterministically:
  parses ```action blocks -> executes them (read/list/search/run/write/patch,
  plus `agent` which delegates one generalized subtask to a local Cursor agent
  via the Cursor SDK) -> sends back observations -> repeats until a finish
  block or budget runs out.

The agent action prefers the Cursor CLI (`agent login`, billed to the user's
Cursor subscription - no API key) and falls back to the Python SDK with
CURSOR_API_KEY; missing both, it degrades gracefully (GPT is told to use
read/search/run instead).

Protocol spec: HARNESS_PROTOCOL.md (next to this script)
Browser transport is reused from gpt_web_relay.py in this same directory
(persistent login).

Commands
--------
  python gpt_harness.py run --goal "fix failing pytest" --repo e:/skill/Test/bridge-skill-testlab
      Full loop against web ChatGPT (run `gpt_web_relay.py login` once first).

  python gpt_harness.py test-exec --actions sample.md --repo <path>
      Offline: parse+execute action blocks from a file, print the observation.
      No browser needed - use this to validate the executor and the protocol.

Options: --check "<cmd>" (acceptance gate: baseline auto-sent, finish "done"
         only accepted when the command exits 0), --max-rounds N (15),
         --allow "<cmd prefix>" (repeatable), --yolo, --new-chat,
         --dry-run (parse only, execute nothing).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------- constants

ACTION_FENCE_RE = re.compile(r"```action\s*\n(.*?)```", re.DOTALL)
PAYLOAD_MARK_RE = re.compile(r"^---(FIND|REPLACE|CONTENT)---\s*$", re.MULTILINE)

DEFAULT_MAX_ROUNDS = 15
MAX_ACTIONS_PER_ROUND = 5
RUN_TIMEOUT_S = 300
OUTPUT_LIMIT = 8_000  # chars per action result
SEARCH_LIMIT = 100    # matches
READ_LIMIT = 40_000   # chars per read

DEFAULT_ALLOW = [
    "pytest", "python -m pytest", "python -m py_compile", "python -V",
    "git status", "git diff", "git log", "git show", "git rev-parse",
    "pip list", "ls", "dir",
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules",
             ".venv", "venv", ".harness", ".chatgpt-profile", ".egg-info"}

PROTOCOL_BRIEF = """\
## How to reply (protocol)

You drive a deterministic local executor. Reply with 1-5 ```action fenced blocks.
Each block: one JSON object; code payloads follow raw markers (no JSON escaping).

No-payload actions (single JSON line):
  {"id":"s1","type":"read","path":"app/x.py","start_line":1,"end_line":80}
  {"id":"s2","type":"list","path":".","depth":2}
  {"id":"s3","type":"search","pattern":"def list_tasks","glob":"*.py"}
  {"id":"s4","type":"run","cmd":"pytest -q","timeout_s":300}
  {"id":"s8","type":"agent","prompt":"Summarize the auth flow across app/ in <=10 bullets"}
  {"id":"s9","type":"finish","status":"done","summary":"what was accomplished"}

The agent action delegates ONE generalized subtask to a local Cursor coding
agent with full access to this repo. Use it for fuzzy or repetitive work that
would otherwise cost many rounds: multi-file reading and summarizing, tracing
a call chain, locating where a behavior is implemented, or mechanical
multi-file edits. Phrase the prompt as a self-contained task with the exact
report you want back. Its report is LLM prose, NOT ground truth - verify
load-bearing claims with read/run before building on them.

Payload actions (JSON header, then raw text after markers):
  {"id":"s5","type":"write","path":"app/new.py"}
  ---CONTENT---
  <entire file content, raw>

  {"id":"s6","type":"patch","path":"app/x.py"}
  ---FIND---
  <exact existing text, must occur exactly once>
  ---REPLACE---
  <replacement text>

Rules:
- EVERY reply must contain at least one ```action block. A reply that is only
  prose does nothing and wastes one round of your budget.
- Actions run in order. Only a failed write/patch skips the rest of the round;
  a failed read/list/search does not block later actions.
- run reports the exit code as an observation; a failing test run is NOT an
  action failure.
- patch FIND must match exactly once. Whitespace-only differences are
  tolerated (line-trimmed fallback), but prefer copying exact text from a read.
- Payloads are written to disk VERBATIM. Format them exactly as the file
  should look: normal single-spaced code, no extra blank line between every
  statement, no markdown, no line-number prefixes.
- run commands are allowlisted (tests, git read-only); destructive shell is rejected.
- Batch your evidence gathering: up to 5 reads/searches in ONE round.
- Prefer small verifiable steps: change -> run check -> observe.
- Text outside action blocks is ignored by the executor (fine for brief reasoning).
- When the goal is met (or truly blocked), send a finish action. If an
  acceptance check is configured, finish "done" is only accepted when that
  check passes - the harness runs it itself and rejects premature finishes."""


def log(msg: str) -> None:
    print(f"[harness] {msg}", flush=True)


def truncate(text: str, limit: int = OUTPUT_LIMIT) -> str:
    if len(text) <= limit:
        return text
    head, tail = 1_000, limit - 1_000
    return text[:head] + f"\n...[truncated {len(text) - limit} chars]...\n" + text[-tail:]


# ----------------------------------------------------------------- parsing

def parse_actions(reply: str) -> tuple[list[dict], list[str]]:
    """Extract action dicts from ```action fences. Returns (actions, errors)."""
    actions, errors = [], []
    for i, raw in enumerate(ACTION_FENCE_RE.findall(reply), 1):
        marks = list(PAYLOAD_MARK_RE.finditer(raw))
        header_text = raw[: marks[0].start()] if marks else raw
        try:
            action = json.loads(header_text.strip())
        except json.JSONDecodeError as exc:
            errors.append(f"block {i}: header is not valid JSON ({exc})")
            continue
        if not isinstance(action, dict) or "type" not in action:
            errors.append(f"block {i}: header must be a JSON object with a 'type'")
            continue
        # attach raw payload sections
        for j, m in enumerate(marks):
            end = marks[j + 1].start() if j + 1 < len(marks) else len(raw)
            section = raw[m.end():end]
            # strip exactly one leading newline and one trailing newline
            section = section[1:] if section.startswith("\n") else section
            section = section[:-1] if section.endswith("\n") else section
            action[f"_{m.group(1).lower()}"] = section
        action.setdefault("id", f"a{i}")
        actions.append(action)
    return actions, errors


# --------------------------------------------------------------- execution

class Executor:
    def __init__(self, repo: Path, allow: list[str], yolo: bool = False,
                 agent_model: str = "composer-2.5"):
        self.repo = repo.resolve()
        self.allow = allow
        self.yolo = yolo
        self.agent_model = agent_model

    def _jail(self, rel: str) -> Path:
        p = (self.repo / rel).resolve()
        if not str(p).startswith(str(self.repo)):
            raise PermissionError(f"path escapes repo root: {rel}")
        return p

    def _nearest_listing(self, missing: Path) -> str:
        """Help GPT fix a bad path: show what the closest existing dir contains."""
        d = missing.parent
        while not d.is_dir() and d != self.repo:
            d = d.parent
        entries = sorted(e.name + ("/" if e.is_dir() else "")
                         for e in d.iterdir()
                         if e.name not in SKIP_DIRS and not e.name.endswith(".egg-info"))
        rel = d.relative_to(self.repo) or "."
        return f"contents of nearest existing dir `{rel}`: {', '.join(entries) or '(empty)'}"

    def execute(self, a: dict) -> tuple[bool, str]:
        """Returns (ok, human-readable result)."""
        try:
            fn = getattr(self, f"do_{a['type']}", None)
            if fn is None:
                return False, f"unknown action type: {a['type']}"
            return fn(a)
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    # -- read-only

    def do_read(self, a) -> tuple[bool, str]:
        p = self._jail(a["path"])
        if not p.is_file():
            return False, f"no such file: {a['path']}\n{self._nearest_listing(p)}"
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        lo = max(int(a.get("start_line", 1)), 1)
        hi = min(int(a.get("end_line", len(lines))), len(lines))
        body = "\n".join(f"{n:>5}|{lines[n - 1]}" for n in range(lo, hi + 1))
        return True, truncate(body, READ_LIMIT)

    def do_list(self, a) -> tuple[bool, str]:
        root = self._jail(a.get("path", "."))
        depth = int(a.get("depth", 2))
        out = []
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root)
            if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts):
                continue
            if len(rel.parts) > depth:
                continue
            out.append(("  " * (len(rel.parts) - 1)) + rel.parts[-1] + ("/" if p.is_dir() else ""))
        return True, truncate("\n".join(out) or "(empty)")

    def do_search(self, a) -> tuple[bool, str]:
        pat = re.compile(a["pattern"])
        glob = a.get("glob", "*")
        root = self._jail(a.get("path", "."))
        hits = []
        for p in root.rglob("*"):
            if not p.is_file() or p.stat().st_size > 1_000_000:
                continue
            rel = p.relative_to(self.repo)
            if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts):
                continue
            if not fnmatch.fnmatch(p.name, glob):
                continue
            try:
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if pat.search(line):
                        hits.append(f"{rel}:{n}:{line.strip()}")
                        if len(hits) >= SEARCH_LIMIT:
                            hits.append(f"...capped at {SEARCH_LIMIT} matches")
                            return True, truncate("\n".join(hits))
            except OSError:
                continue
        return True, truncate("\n".join(hits) or "(no matches)")

    # -- run

    def do_run(self, a) -> tuple[bool, str]:
        cmd = a["cmd"].strip()
        if not self.yolo and not any(cmd.startswith(pfx) for pfx in self.allow):
            return False, (f"command rejected by allowlist: {cmd!r}. "
                           f"Allowed prefixes: {', '.join(self.allow)}")
        proc = subprocess.run(
            cmd, shell=True, cwd=str(self.repo), capture_output=True,
            text=True, timeout=int(a.get("timeout_s", RUN_TIMEOUT_S)),
            encoding="utf-8", errors="replace",
        )
        out = (proc.stdout or "") + (("\n--- stderr ---\n" + proc.stderr) if proc.stderr else "")
        # A nonzero exit (e.g. failing tests) is a valid observation, not an
        # action failure - it must not skip the remaining actions of the round.
        return True, f"exit {proc.returncode}\n{truncate(out)}"

    # -- mutating

    def do_write(self, a) -> tuple[bool, str]:
        if "_content" not in a:
            return False, "write requires a ---CONTENT--- payload"
        p = self._jail(a["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        body = a["_content"] if a["_content"].endswith("\n") else a["_content"] + "\n"
        # newline="\n" keeps LF endings on Windows (avoids whole-file CRLF diffs)
        p.write_text(body, encoding="utf-8", newline="\n")
        return True, f"wrote {len(a['_content'])} chars to {a['path']}"

    @staticmethod
    def _fuzzy_spans(text: str, find: str) -> list[tuple[int, int]]:
        """Char spans where FIND matches ignoring per-line leading/trailing whitespace."""
        file_lines = text.splitlines(keepends=True)
        find_lines = [ln.strip() for ln in find.splitlines()]
        if not find_lines:
            return []
        spans, offset = [], 0
        offsets = []
        for ln in file_lines:
            offsets.append(offset)
            offset += len(ln)
        n = len(find_lines)
        for i in range(len(file_lines) - n + 1):
            if all(file_lines[i + j].strip() == find_lines[j] for j in range(n)):
                start = offsets[i]
                end = offsets[i + n - 1] + len(file_lines[i + n - 1])
                spans.append((start, end))
        return spans

    def do_patch(self, a) -> tuple[bool, str]:
        if "_find" not in a or "_replace" not in a:
            return False, "patch requires ---FIND--- and ---REPLACE--- payloads"
        p = self._jail(a["path"])
        text = p.read_text(encoding="utf-8")
        want = int(a.get("count", 1))
        found = text.count(a["_find"])
        if found == want:
            p.write_text(text.replace(a["_find"], a["_replace"], want),
                         encoding="utf-8", newline="\n")
            return True, f"patched {a['path']} ({want} replacement)"

        # Whitespace-tolerant fallback: match per-line stripped content.
        spans = self._fuzzy_spans(text, a["_find"])
        if len(spans) == want:
            new = text
            for start, end in reversed(spans):
                repl = a["_replace"]
                if new[start:end].endswith("\n") and not repl.endswith("\n"):
                    repl += "\n"
                new = new[:start] + repl + new[end:]
            p.write_text(new, encoding="utf-8", newline="\n")
            return True, (f"patched {a['path']} ({want} replacement, "
                          "whitespace-tolerant match)")

        # No usable match: help GPT correct FIND in one round.
        first = a["_find"].splitlines()[0].strip() if a["_find"].splitlines() else ""
        hints = [f"  line {k}: {ln}"
                 for k, ln in enumerate(text.splitlines(), 1)
                 if first and ln.strip() == first][:3]
        hint_txt = ("\nLines matching the first FIND line:\n" + "\n".join(hints)
                    ) if hints else "\nThe first FIND line does not occur in the file at all."
        return False, (f"FIND occurs {found} time(s) exactly and {len(spans)} time(s) "
                       f"whitespace-tolerantly, expected {want}; file unchanged.{hint_txt}\n"
                       "Re-read the file and copy the exact text, or use write.")

    # -- delegation

    @staticmethod
    def _cursor_cli() -> str | None:
        """Locate the Cursor agent CLI (account login, no API key needed)."""
        import os
        import shutil
        found = shutil.which("agent") or shutil.which("cursor-agent")
        if found:
            return found
        default = Path(os.environ.get("LOCALAPPDATA", "")) / "cursor-agent" / "agent.cmd"
        return str(default) if default.is_file() else None

    def do_agent(self, a) -> tuple[bool, str]:
        """Delegate one generalized subtask to a local Cursor agent.

        Prefers the Cursor CLI (browser account login via `agent login`);
        falls back to the Python SDK if CURSOR_API_KEY is set."""
        prompt = a.get("prompt", "").strip()
        if not prompt:
            return False, "agent requires a non-empty 'prompt' field"
        timeout = int(a.get("timeout_s", 900))

        cli = self._cursor_cli()
        if cli:
            # cmd.exe treats newlines as command separators even inside quotes;
            # prompts are natural language, so flattening them is safe.
            flat = " ".join(prompt.split())
            # --trust: the repo is the user's own workspace. No -f/--force:
            # the delegated agent may edit files but not run arbitrary shell.
            argv = [cli, "-p", flat, "--output-format", "text",
                    "--model", self.agent_model, "--trust"]
            if cli.lower().endswith((".cmd", ".bat", ".ps1")):
                argv = ["cmd", "/c"] + argv
            proc = subprocess.run(
                argv, cwd=str(self.repo), capture_output=True, text=True,
                timeout=timeout, encoding="utf-8", errors="replace",
            )
            out = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            if proc.returncode == 0 and out:
                return True, truncate(out)
            blob = (out + err).lower()
            if "not logged in" in blob or "authentication required" in blob:
                return False, ("Cursor CLI is not logged in; agent delegation is "
                               "unavailable. Use read/search/run instead.")
            return False, f"cursor agent CLI exit {proc.returncode}\n{truncate(out or err)}"

        try:
            from cursor_sdk import Agent, AgentOptions, LocalAgentOptions
        except ImportError:
            return False, ("neither the Cursor CLI nor cursor-sdk is available; "
                           "agent delegation is unavailable. Use read/search/run instead.")
        import os
        if not os.environ.get("CURSOR_API_KEY"):
            return False, ("CURSOR_API_KEY is not set and the Cursor CLI is not "
                           "installed; agent delegation is unavailable. "
                           "Use read/search/run instead.")
        result = Agent.prompt(
            prompt,
            AgentOptions(
                model=self.agent_model,
                local=LocalAgentOptions(cwd=str(self.repo)),
            ),
        )
        status = getattr(result, "status", "?")
        text = getattr(result, "result", None) or "(no text result)"
        return status == "finished", f"status {status}\n{truncate(text)}"

    def do_finish(self, a) -> tuple[bool, str]:
        return True, f"finish: {a.get('status', '?')} - {a.get('summary', '')}"


def run_actions(executor: Executor, actions: list[dict],
                errors: list[str]) -> list[dict]:
    """Execute in order; a failed write/patch skips the rest of the round
    (later actions likely depend on the edit), read-only failures do not."""
    if len(actions) > MAX_ACTIONS_PER_ROUND:
        ignored = ", ".join(a["id"] for a in actions[MAX_ACTIONS_PER_ROUND:])
        errors.append(f"only {MAX_ACTIONS_PER_ROUND} actions per round; "
                      f"ignored: {ignored}. Re-send them next round.")
    results, blocked = [], False
    for a in actions[:MAX_ACTIONS_PER_ROUND]:
        if a["type"] == "finish":
            results.append({"id": a["id"], "type": "finish", "ok": True,
                            "detail": "", "action": a})
            continue
        if blocked:
            results.append({"id": a["id"], "type": a["type"], "ok": None,
                            "detail": "skipped - an earlier edit failed", "action": a})
            continue
        ok, detail = executor.execute(a)
        log(f"  {a['id']} {a['type']}: {'ok' if ok else 'FAIL'}")
        results.append({"id": a["id"], "type": a["type"], "ok": ok,
                        "detail": detail, "action": a})
        if not ok and a["type"] in ("write", "patch"):
            blocked = True
    return results


# ----------------------------------------------------------------- packets

def describe(a: dict) -> str:
    return {
        "read": lambda: f"read `{a.get('path')}`",
        "list": lambda: f"list `{a.get('path', '.')}`",
        "search": lambda: f"search `{a.get('pattern')}`",
        "run": lambda: f"run `{a.get('cmd')}`",
        "write": lambda: f"write `{a.get('path')}`",
        "patch": lambda: f"patch `{a.get('path')}`",
        "agent": lambda: f"agent `{(a.get('prompt') or '')[:60]}`",
        "finish": lambda: "finish",
    }.get(a.get("type"), lambda: a.get("type", "?"))()


def repo_facts(executor: Executor) -> str:
    facts = []
    for label, cmd in [("branch", "git rev-parse --abbrev-ref HEAD"),
                       ("git status", "git status --short")]:
        try:
            p = subprocess.run(cmd, shell=True, cwd=str(executor.repo),
                               capture_output=True, text=True, timeout=30,
                               encoding="utf-8", errors="replace")
            facts.append(f"- {label}: {p.stdout.strip() or '(clean)'}")
        except Exception:
            facts.append(f"- {label}: (unavailable)")
    _, tree = executor.do_list({"path": ".", "depth": 2})
    return "\n".join(facts) + "\n\nTop-level tree (depth 2):\n```text\n" + tree + "\n```"


def run_check(repo: Path, cmd: str) -> tuple[bool, str]:
    """Run the trusted acceptance command (user-provided, not allowlisted)."""
    proc = subprocess.run(
        cmd, shell=True, cwd=str(repo), capture_output=True, text=True,
        timeout=600, encoding="utf-8", errors="replace",
    )
    out = (proc.stdout or "") + (("\n--- stderr ---\n" + proc.stderr) if proc.stderr else "")
    return proc.returncode == 0, f"exit {proc.returncode}\n{truncate(out)}"


def task_packet(goal: str, executor: Executor, budget: int,
                check: str | None, baseline: str | None) -> str:
    check_section = ""
    if check:
        check_section = f"""
## Acceptance Check (auto-collected baseline)
The harness ran the acceptance command for you - no need to re-collect this:
- command: `{check}`
- baseline output:
```text
{baseline}
```
Your finish "done" is only accepted after this command exits 0; the harness
verifies it itself and rejects premature finishes.
"""
    return f"""# HARNESS_TO_GPT: Task

You are the sole reasoning engine of an automated coding harness running on the
user's machine. A deterministic executor (not an LLM) parses and runs your
action blocks and reports raw results back. You never guess file contents or
command output - you request them with actions.

{PROTOCOL_BRIEF}

## Goal
{goal}
{check_section}
## Repo Facts (auto-collected)
{repo_facts(executor)}

## Budget
- Max rounds: {budget}. Each of your replies costs one round.

Start by collecting the evidence you need. Reply with action blocks only."""


def observation_packet(goal: str, rnd: int, budget: int,
                       results: list[dict], errors: list[str]) -> str:
    parts = [f"# HARNESS_TO_GPT: Observation",
             "",
             "## Session",
             f"- Task: {goal}",
             f"- Round: {rnd} / {budget}",
             "",
             "## Results"]
    for r in results:
        status = "ok" if r["ok"] else ("skipped" if r["ok"] is None else "FAIL")
        if r["type"] == "run" and r["ok"] and r["detail"].startswith("exit "):
            status = r["detail"].split("\n", 1)[0]  # e.g. "exit 1"
        parts.append(f"### {r['id']} · {describe(r['action'])} · {status}")
        if r["detail"]:
            parts.append("```text\n" + r["detail"] + "\n```")
    if errors:
        parts += ["", "## Protocol Errors"] + [f"- {e}" for e in errors]
    parts += ["", "Reply with 1-5 ```action blocks (raw payloads after markers), "
                  "or a finish block when done."]
    return "\n".join(parts)


# -------------------------------------------------------------- session/io

def snapshot(repo: Path) -> None:
    hdir = repo / ".harness"
    hdir.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        head = subprocess.run("git rev-parse HEAD", shell=True, cwd=str(repo),
                              capture_output=True, text=True).stdout.strip()
        diff = subprocess.run("git diff", shell=True, cwd=str(repo),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout
        (hdir / f"backup-{ts}.txt").write_text(
            f"HEAD: {head}\n\n{diff}", encoding="utf-8")
        log(f"snapshot saved to .harness/backup-{ts}.txt (HEAD {head[:9]})")
    except Exception as exc:
        log(f"snapshot skipped: {exc}")


def save_session(repo: Path, state: dict) -> None:
    hdir = repo / ".harness"
    hdir.mkdir(exist_ok=True)
    (hdir / "session.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# -----------------------------------------------------------------命令

def cmd_run(args) -> int:
    from playwright.sync_api import sync_playwright
    import gpt_web_relay as relay

    repo = Path(args.repo).resolve()
    allow = DEFAULT_ALLOW + (args.allow or [])
    if args.check:
        allow.append(args.check)  # GPT may also run the acceptance command
    executor = Executor(repo, allow, args.yolo, agent_model=args.agent_model)
    snapshot(repo)
    state = {"goal": args.goal, "repo": str(repo), "check": args.check,
             "rounds": [], "started_at": datetime.now().isoformat()}

    baseline = None
    if args.check:
        log(f"collecting baseline: {args.check}")
        _, baseline = run_check(repo, args.check)

    with sync_playwright() as p:
        context = relay.launch_context(p)
        page = relay.open_chat(context, new_chat=args.new_chat)
        relay.wait_for_login(page)

        outbound = task_packet(args.goal, executor, args.max_rounds,
                               args.check, baseline)
        parse_failures = 0
        for rnd in range(1, args.max_rounds + 1):
            log(f"round {rnd}/{args.max_rounds}: sending {len(outbound)} chars")
            try:
                reply = relay.relay_once(page, outbound)
            except Exception as exc:
                log(f"RELAY ERROR (round {rnd}): {type(exc).__name__}: {exc}")
                log("aborting run; local files are untouched by this failure "
                    "(see .harness/backup-*.txt for the pre-run state)")
                state["error"] = f"{type(exc).__name__}: {exc}"
                save_session(repo, state)
                context.close()
                return 1
            actions, errors = parse_actions(reply)

            if not actions:
                parse_failures += 1
                log(f"no valid action blocks (failure {parse_failures}/2)")
                if parse_failures >= 2:
                    log("aborting: 2 consecutive protocol failures")
                    break
                outbound = (observation_packet(args.goal, rnd, args.max_rounds, [],
                                               errors or ["no ```action blocks found"])
                            + "\n\nReminder of the reply format:\n\n" + PROTOCOL_BRIEF)
                continue
            parse_failures = 0

            results = run_actions(executor, actions, errors)
            state["rounds"].append({
                "round": rnd,
                "actions": [{"id": r["id"], "type": r["type"], "ok": r["ok"]}
                            for r in results],
            })
            save_session(repo, state)

            fin = next((r for r in results if r["type"] == "finish"), None)
            if fin:
                a = fin["action"]
                if args.check and a.get("status") == "done":
                    ok, detail = run_check(repo, args.check)
                    if not ok:
                        log("finish REJECTED: acceptance check failed")
                        state["rounds"][-1]["finish_rejected"] = True
                        save_session(repo, state)
                        outbound = (
                            "# HARNESS_TO_GPT: Finish Rejected\n\n"
                            "You sent finish \"done\" but the acceptance check "
                            f"still fails.\n\n- command: `{args.check}`\n- output:\n"
                            f"```text\n{detail}\n```\n\n"
                            "The goal is not met. Continue working: reply with "
                            "1-5 ```action blocks, or finish with status "
                            "\"blocked\" if you are truly stuck.")
                        continue
                log(f"FINISH ({a.get('status')}): {a.get('summary', '')}")
                state["finish"] = {"status": a.get("status"),
                                   "summary": a.get("summary")}
                save_session(repo, state)
                context.close()
                return 0

            outbound = observation_packet(args.goal, rnd, args.max_rounds,
                                          results, errors)
        else:
            log("budget exhausted without finish")
        context.close()
    save_session(repo, state)
    return 1


def cmd_test_exec(args) -> int:
    repo = Path(args.repo).resolve()
    executor = Executor(repo, DEFAULT_ALLOW + (args.allow or []), args.yolo,
                        agent_model=args.agent_model)
    text = Path(args.actions).read_text(encoding="utf-8")
    actions, errors = parse_actions(text)
    log(f"parsed {len(actions)} action(s), {len(errors)} error(s)")
    if args.dry_run:
        print(json.dumps(actions, ensure_ascii=False, indent=2))
        for e in errors:
            print("ERROR:", e)
        return 0
    results = run_actions(executor, actions, errors)
    print(observation_packet("(test-exec)", 1, 1, results, errors))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="gpt_harness",
                                 description="Codex-style loop driven by web ChatGPT.")
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--repo", default=".", help="repo root (default: cwd)")
        p.add_argument("--allow", action="append", help="extra allowed cmd prefix")
        p.add_argument("--yolo", action="store_true", help="disable cmd allowlist")
        p.add_argument("--agent-model", default="composer-2.5",
                       help="Cursor SDK model for delegated agent subtasks")

    p_run = sub.add_parser("run", help="full loop against web ChatGPT")
    p_run.add_argument("--goal", required=True)
    p_run.add_argument("--check", help="acceptance command; baseline is sent to GPT "
                                       "and finish 'done' is only accepted when it exits 0")
    p_run.add_argument("--max-rounds", type=int, default=DEFAULT_MAX_ROUNDS)
    p_run.add_argument("--new-chat", action="store_true")
    common(p_run)

    p_test = sub.add_parser("test-exec", help="offline: execute action blocks from a file")
    p_test.add_argument("--actions", required=True, help="markdown file with ```action blocks")
    p_test.add_argument("--dry-run", action="store_true", help="parse only")
    common(p_test)

    args = ap.parse_args()
    return {"run": cmd_run, "test-exec": cmd_test_exec}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
