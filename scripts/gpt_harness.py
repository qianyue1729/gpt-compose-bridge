"""GPT Harness v2a - Codex-style agent loop driven by web ChatGPT.

Web GPT is the only reasoning engine. This harness deterministically:
  parses ```action blocks -> executes them (read/list/search/run/write/patch)
  -> sends back observations -> repeats until a finish block or budget runs out.

Protocol spec: scripts/HARNESS_PROTOCOL.md
Browser transport is reused from scripts/gpt_web_relay.py (persistent login).

Commands
--------
  python gpt_harness.py run --goal "fix failing pytest" --repo e:/skill/Test/bridge-skill-testlab
      Full loop against web ChatGPT (run `gpt_web_relay.py login` once first).

  python gpt_harness.py test-exec --actions sample.md --repo <path>
      Offline: parse+execute action blocks from a file, print the observation.
      No browser needed - use this to validate the executor and the protocol.

Options: --max-rounds N (15), --allow "<cmd prefix>" (repeatable), --yolo,
         --new-chat, --dry-run (parse only, execute nothing).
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
  {"id":"s9","type":"finish","status":"done","summary":"what was accomplished"}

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
- Actions run in order; if one fails the rest of the round is skipped.
- patch FIND must match exactly once or nothing is changed.
- run commands are allowlisted (tests, git read-only); destructive shell is rejected.
- Prefer small verifiable steps: change -> run check -> observe.
- Text outside action blocks is ignored by the executor (fine for brief reasoning).
- When the goal is met (or truly blocked), send a finish action."""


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
    def __init__(self, repo: Path, allow: list[str], yolo: bool = False):
        self.repo = repo.resolve()
        self.allow = allow
        self.yolo = yolo

    def _jail(self, rel: str) -> Path:
        p = (self.repo / rel).resolve()
        if not str(p).startswith(str(self.repo)):
            raise PermissionError(f"path escapes repo root: {rel}")
        return p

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
        return proc.returncode == 0, f"exit {proc.returncode}\n{truncate(out)}"

    # -- mutating

    def do_write(self, a) -> tuple[bool, str]:
        if "_content" not in a:
            return False, "write requires a ---CONTENT--- payload"
        p = self._jail(a["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(a["_content"] + "\n" if not a["_content"].endswith("\n") else a["_content"],
                     encoding="utf-8")
        return True, f"wrote {len(a['_content'])} chars to {a['path']}"

    def do_patch(self, a) -> tuple[bool, str]:
        if "_find" not in a or "_replace" not in a:
            return False, "patch requires ---FIND--- and ---REPLACE--- payloads"
        p = self._jail(a["path"])
        text = p.read_text(encoding="utf-8")
        want = int(a.get("count", 1))
        found = text.count(a["_find"])
        if found != want:
            return False, (f"FIND occurs {found} time(s), expected {want}; file unchanged. "
                           "Make FIND unique (add surrounding lines) or use write.")
        p.write_text(text.replace(a["_find"], a["_replace"], want), encoding="utf-8")
        return True, f"patched {a['path']} ({want} replacement)"

    def do_finish(self, a) -> tuple[bool, str]:
        return True, f"finish: {a.get('status', '?')} - {a.get('summary', '')}"


def run_actions(executor: Executor, actions: list[dict],
                errors: list[str]) -> list[dict]:
    """Execute in order; skip the rest after the first failure."""
    if len(actions) > MAX_ACTIONS_PER_ROUND:
        ignored = ", ".join(a["id"] for a in actions[MAX_ACTIONS_PER_ROUND:])
        errors.append(f"only {MAX_ACTIONS_PER_ROUND} actions per round; "
                      f"ignored: {ignored}. Re-send them next round.")
    results, failed = [], False
    for a in actions[:MAX_ACTIONS_PER_ROUND]:
        if a["type"] == "finish":
            results.append({"id": a["id"], "type": "finish", "ok": True,
                            "detail": "", "action": a})
            continue
        if failed:
            results.append({"id": a["id"], "type": a["type"], "ok": None,
                            "detail": "skipped - earlier action failed", "action": a})
            continue
        ok, detail = executor.execute(a)
        log(f"  {a['id']} {a['type']}: {'ok' if ok else 'FAIL'}")
        results.append({"id": a["id"], "type": a["type"], "ok": ok,
                        "detail": detail, "action": a})
        if not ok:
            failed = True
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


def task_packet(goal: str, executor: Executor, budget: int) -> str:
    return f"""# HARNESS_TO_GPT: Task

You are the sole reasoning engine of an automated coding harness running on the
user's machine. A deterministic executor (not an LLM) parses and runs your
action blocks and reports raw results back. You never guess file contents or
command output - you request them with actions.

{PROTOCOL_BRIEF}

## Goal
{goal}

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
    executor = Executor(repo, DEFAULT_ALLOW + (args.allow or []), args.yolo)
    snapshot(repo)
    state = {"goal": args.goal, "repo": str(repo), "rounds": [],
             "started_at": datetime.now().isoformat()}

    with sync_playwright() as p:
        context = relay.launch_context(p)
        page = relay.open_chat(context, new_chat=args.new_chat)
        relay.wait_for_login(page)

        outbound = task_packet(args.goal, executor, args.max_rounds)
        parse_failures = 0
        for rnd in range(1, args.max_rounds + 1):
            log(f"round {rnd}/{args.max_rounds}: sending {len(outbound)} chars")
            reply = relay.relay_once(page, outbound)
            actions, errors = parse_actions(reply)

            if not actions:
                parse_failures += 1
                log(f"no valid action blocks (failure {parse_failures}/2)")
                if parse_failures >= 2:
                    log("aborting: 2 consecutive protocol failures")
                    break
                outbound = observation_packet(args.goal, rnd, args.max_rounds, [],
                                              errors or ["no ```action blocks found"])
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
    executor = Executor(repo, DEFAULT_ALLOW + (args.allow or []), args.yolo)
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

    p_run = sub.add_parser("run", help="full loop against web ChatGPT")
    p_run.add_argument("--goal", required=True)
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
