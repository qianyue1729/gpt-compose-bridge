"""GPT Web Relay - automates the ChatGPT-web side of the GPT-Compose Bridge.

Turns the manual copy/paste relay into (almost) one keystroke each way:

  Cursor Compose ──copy──> [this script] ──> chatgpt.com ──> [this script] ──paste──> Cursor

Commands
--------
  python gpt_web_relay.py login
      Open a persistent browser window. Log in to chatgpt.com manually once.
      The session is saved to scripts/.chatgpt-profile and reused afterwards.

  python gpt_web_relay.py send --in handoff.md [--out reply.md] [--new-chat]
      Send one relay message from a file, wait for the full reply,
      write it to --out (default: print to stdout) and the clipboard.

  python gpt_web_relay.py watch [--new-chat]
      Clipboard mode (recommended). The script watches your clipboard:
      - You copy a full "# COMPOSE_TO_GPT ..." (or "# COMPOSE_RESULT ...")
        block in Cursor.
      - The script pastes it into ChatGPT, waits for the reply to finish,
        and puts the reply back into your clipboard.
      - You paste it into Cursor. That's the whole loop.
      Stop with Ctrl+C.

Notes
-----
- The browser runs headed (visible). If Cloudflare or login challenges
  appear, solve them in the window; the script just waits.
- Automating the ChatGPT web UI may conflict with OpenAI's terms of use
  and can break when the UI changes. The OpenAI API is the sanctioned
  alternative if this matters to you.

Dependencies: playwright, pyperclip  (plus: python -m playwright install chromium
if Chrome is not installed; with Chrome present the script uses it directly).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PROFILE_DIR = Path(__file__).resolve().parent / ".chatgpt-profile"
CHATGPT_URL = "https://chatgpt.com/"

PROMPT_INPUT = "#prompt-textarea"
SEND_BUTTON = '[data-testid="send-button"]'
STOP_BUTTON = '[data-testid="stop-button"]'
ASSISTANT_MSG = '[data-message-author-role="assistant"]'
COPY_TURN_BUTTON = '[data-testid="copy-turn-action-button"]'

# Clipboard contents starting with one of these headers are treated as
# outbound relay messages (see gpt-compose-bridge SKILL.md, Message types).
OUTBOUND_HEADERS = ("# COMPOSE_TO_GPT", "# COMPOSE_RESULT")

REPLY_TIMEOUT_S = 900  # 15 min ceiling for one GPT answer
POLL_INTERVAL_S = 1.0


def log(msg: str) -> None:
    print(f"[relay] {msg}", flush=True)


def launch_context(playwright):
    """Persistent context so the ChatGPT login survives restarts."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    kwargs = dict(
        headless=False,
        viewport=None,
        args=["--disable-blink-features=AutomationControlled"],
    )
    try:
        return playwright.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="chrome", **kwargs
        )
    except Exception:
        log("system Chrome not available, falling back to bundled Chromium")
        return playwright.chromium.launch_persistent_context(str(PROFILE_DIR), **kwargs)


def open_chat(context, new_chat: bool):
    page = context.pages[0] if context.pages else context.new_page()
    if new_chat or "chatgpt.com" not in page.url:
        page.goto(CHATGPT_URL, wait_until="domcontentloaded")
    return page


def wait_for_login(page) -> None:
    """Block until the prompt textarea exists (i.e. user is logged in)."""
    log("waiting for chatgpt.com prompt box (log in / solve challenges if asked)...")
    page.wait_for_selector(PROMPT_INPUT, timeout=0)
    log("logged in, prompt box ready")


def send_message(page, text: str) -> None:
    box = page.locator(PROMPT_INPUT)
    box.click()
    # fill() sets content without key events, so newlines never trigger send.
    box.fill(text)
    page.wait_for_selector(f"{SEND_BUTTON}:not([disabled])", timeout=30_000)
    page.locator(SEND_BUTTON).click()
    log(f"sent {len(text)} chars")


def wait_for_reply_complete(page) -> None:
    """Streaming shows a stop button; the reply is done when it goes away."""
    try:
        page.wait_for_selector(STOP_BUTTON, timeout=30_000)
    except Exception:
        pass  # very short replies may finish before we observe the button
    page.wait_for_selector(STOP_BUTTON, state="hidden", timeout=REPLY_TIMEOUT_S * 1000)
    time.sleep(1.5)  # let the DOM settle


def extract_last_reply(page) -> str:
    """Prefer the message copy button (yields markdown); fall back to innerText."""
    import pyperclip

    last = page.locator(ASSISTANT_MSG).last
    try:
        last.scroll_into_view_if_needed()
        last.hover()
        pyperclip.copy("")  # so we can tell whether the button actually copied
        page.locator(COPY_TURN_BUTTON).last.click(timeout=5_000)
        time.sleep(0.5)
        text = pyperclip.paste()
        if text.strip():
            return text
    except Exception:
        pass
    return last.inner_text()


def relay_once(page, outbound: str) -> str:
    send_message(page, outbound)
    wait_for_reply_complete(page)
    reply = extract_last_reply(page)
    log(f"received {len(reply)} chars")
    return reply


# ---------------------------------------------------------------- commands


def cmd_login(args) -> int:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        context = launch_context(p)
        page = open_chat(context, new_chat=True)
        wait_for_login(page)
        log("session saved. Close the window or press Ctrl+C.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        context.close()
    return 0


def cmd_send(args) -> int:
    import pyperclip
    from playwright.sync_api import sync_playwright

    text = Path(args.infile).read_text(encoding="utf-8")
    with sync_playwright() as p:
        context = launch_context(p)
        page = open_chat(context, new_chat=args.new_chat)
        wait_for_login(page)
        reply = relay_once(page, text)
        context.close()

    pyperclip.copy(reply)
    if args.outfile:
        Path(args.outfile).write_text(reply, encoding="utf-8")
        log(f"reply written to {args.outfile} (and clipboard)")
    else:
        print(reply)
        log("reply copied to clipboard")
    return 0


def cmd_watch(args) -> int:
    import pyperclip
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        context = launch_context(p)
        page = open_chat(context, new_chat=args.new_chat)
        wait_for_login(page)

        log("watch mode: copy a '# COMPOSE_TO_GPT' / '# COMPOSE_RESULT' block "
            "in Cursor; the GPT reply will land in your clipboard. Ctrl+C to stop.")
        last_seen = pyperclip.paste()
        try:
            while True:
                time.sleep(POLL_INTERVAL_S)
                clip = pyperclip.paste()
                if clip == last_seen or not clip:
                    continue
                last_seen = clip
                if not clip.lstrip().startswith(OUTBOUND_HEADERS):
                    continue
                log("outbound relay message detected in clipboard")
                try:
                    reply = relay_once(page, clip)
                except Exception as exc:
                    log(f"ERROR during relay: {exc}")
                    log("fix the browser window state, then copy the message again")
                    continue
                pyperclip.copy(reply)
                last_seen = reply
                log("reply is in your clipboard - paste it into Cursor")
        except KeyboardInterrupt:
            log("stopped")
        context.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="gpt_web_relay",
        description="Automate the ChatGPT-web side of the GPT-Compose Bridge.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("login", help="open browser for one-time manual ChatGPT login")

    p_send = sub.add_parser("send", help="relay one message from a file")
    p_send.add_argument("--in", dest="infile", required=True, help="file with COMPOSE_TO_GPT text")
    p_send.add_argument("--out", dest="outfile", help="write reply here (default: stdout)")
    p_send.add_argument("--new-chat", action="store_true", help="start a fresh conversation")

    p_watch = sub.add_parser("watch", help="clipboard relay loop (recommended)")
    p_watch.add_argument("--new-chat", action="store_true", help="start a fresh conversation")

    args = parser.parse_args()
    return {"login": cmd_login, "send": cmd_send, "watch": cmd_watch}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
