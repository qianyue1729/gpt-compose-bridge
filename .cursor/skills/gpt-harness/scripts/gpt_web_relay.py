"""GPT Web Relay - browser transport for gpt_harness.py.

Drives chatgpt.com with Playwright using a persistent Chrome profile, so the
login survives across harness runs. This module has no CLI workflow of its
own beyond one-time login; `gpt_harness.py run` is the only consumer of
`launch_context` / `open_chat` / `wait_for_login` / `relay_once`.

Commands
--------
  python gpt_web_relay.py login
      Open a persistent browser window. Log in to chatgpt.com manually once.
      The session is saved to .chatgpt-profile (next to this script) and reused afterwards
      by gpt_harness.py (and by re-running this command, if the session ever
      needs re-authenticating).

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
NO_AUTH_MODAL = '[data-testid="modal-no-auth-rate-limit"]'
SEND_BUTTON = '[data-testid="send-button"]'
STOP_BUTTON = '[data-testid="stop-button"]'
ASSISTANT_MSG = '[data-message-author-role="assistant"]'
COPY_TURN_BUTTON = '[data-testid="copy-turn-action-button"]'

REPLY_TIMEOUT_S = 900  # 15 min ceiling for one GPT answer


def log(msg: str) -> None:
    print(f"[relay] {msg}", flush=True)


class NotLoggedInError(RuntimeError):
    """chatgpt.com is running as anonymous and hit the login-required modal."""


def assert_logged_in(page) -> None:
    if page.locator(NO_AUTH_MODAL).count() > 0:
        raise NotLoggedInError(
            "chatgpt.com shows the login-required modal (anonymous rate limit). "
            "Run `python gpt_web_relay.py login` (from this script's directory), "
            "sign in once, then retry."
        )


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
    assert_logged_in(page)
    log("logged in, prompt box ready")


def send_message(page, text: str) -> None:
    assert_logged_in(page)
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


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="gpt_web_relay",
        description="Browser transport for gpt_harness.py (chatgpt.com via Playwright).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("login", help="open browser for one-time manual ChatGPT login")

    args = parser.parse_args()
    return {"login": cmd_login}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
