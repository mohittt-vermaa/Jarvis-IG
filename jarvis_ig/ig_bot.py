#!/usr/bin/env python3
"""Jarvis-IG — a polite, low-volume Instagram DM auto-reply bot.

The single-file layout is intentional: it can be downloaded and run directly
on Termux, Android, Windows, macOS, or Linux without editing source code.
On first run it asks for the account details in the terminal and stores them
in a private config file in the user's home directory.

Example (Termux)::

    pkg install python python-pillow libjpeg-turbo -y
    curl -o ig_bot.py https://raw.githubusercontent.com/mohittt-vermaa/Jarvis-IG/main/jarvis_ig/ig_bot.py
    python ig_bot.py

Instagram does not officially support DM automation. Keep this tool polite
and low-volume; do not use it for spam, marketing, or mass messaging.
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import os
import subprocess
import sys
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

CONFIG_FILE = Path.home() / ".ig_bot_config.json"
SESSION_FILE = Path.home() / ".ig_session_mohit.json"

DEFAULT_AUTO_REPLY = (
    "Hey! Thanks for messaging me.\n"
    "This is Mohit's auto-reply bot — I'll get back to you personally very soon!"
)
MIN_POLL_INTERVAL = 20
MIN_DELAY = 4
MIN_DELAY_MAX = 12
MAX_SEEN_THREADS = 5_000


@dataclass(frozen=True, slots=True)
class BotConfig:
    """Validated runtime configuration."""

    username: str
    password: str
    auto_reply: str = DEFAULT_AUTO_REPLY
    only_new_threads: bool = True
    poll_interval: int = MIN_POLL_INTERVAL
    delay_min: int = MIN_DELAY
    delay_max: int = MIN_DELAY_MAX

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> BotConfig:
        username = str(data.get("username", "")).strip().lstrip("@")
        password = str(data.get("password", ""))
        if not username or not password:
            raise ValueError("Config must contain a username and password.")

        auto_reply = str(data.get("auto_reply") or DEFAULT_AUTO_REPLY).strip()
        poll_interval = _safe_int(data.get("poll_interval"), MIN_POLL_INTERVAL)
        delay_min = _safe_int(data.get("delay_min"), MIN_DELAY)
        delay_max = _safe_int(data.get("delay_max"), MIN_DELAY_MAX)

        # Preserve the documented polite defaults even if an old config was
        # edited to poll or reply more aggressively.
        poll_interval = max(MIN_POLL_INTERVAL, poll_interval)
        delay_min = max(MIN_DELAY, delay_min)
        delay_max = max(MIN_DELAY_MAX, delay_min, delay_max)

        return cls(
            username=username,
            password=password,
            auto_reply=auto_reply or DEFAULT_AUTO_REPLY,
            only_new_threads=bool(data.get("only_new_threads", True)),
            poll_interval=poll_interval,
            delay_min=delay_min,
            delay_max=delay_max,
        )

    def to_mapping(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "password": self.password,
            "auto_reply": self.auto_reply,
            "only_new_threads": self.only_new_threads,
            "poll_interval": self.poll_interval,
            "delay_min": self.delay_min,
            "delay_max": self.delay_max,
        }


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _restrict_permissions(path: Path) -> None:
    """Best-effort owner-only permissions for credential/session files."""
    if os.name != "posix":
        return
    with contextlib.suppress(OSError):
        path.chmod(0o600)


# ---------------------------------------------------------------------------
# Dependency bootstrap (kept for the beginner-friendly Termux flow)
# ---------------------------------------------------------------------------
def install_package(package: str) -> None:
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])


def ensure_deps() -> None:
    """Install small pure-Python helpers when they are missing.

    Pillow is deliberately not pip-installed here: on Termux it should come
    from ``pkg install python-pillow`` to avoid native build failures.
    """
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print(">>> Pillow not found. On Termux run:")
        print("    pkg install python-pillow -y")
        print("    On PC: pip install Pillow")
        raise SystemExit(1) from None

    for module, package in (
        ("requests", "requests"),
        ("socks", "PySocks"),
        ("Cryptodome", "pycryptodomex"),
        ("typing_extensions", "typing_extensions"),
    ):
        try:
            __import__(module)
        except ImportError:
            print(f">>> Installing {package}...")
            install_package(package)

    # instagrapi 2.1.2 is pinned for Termux compatibility and expects the
    # pure-Python pydantic v1 line rather than pydantic-core/Rust builds.
    need_pydantic_v1 = False
    try:
        import pydantic

        need_pydantic_v1 = int(pydantic.__version__.split(".", maxsplit=1)[0]) >= 2
    except ImportError:
        need_pydantic_v1 = True
    if need_pydantic_v1:
        print(">>> Installing pydantic v1 (Termux-friendly)...")
        install_package("pydantic<2")

    try:
        import instagrapi  # noqa: F401
    except ImportError:
        print(">>> Installing instagrapi...")
        install_package("instagrapi==2.1.2")


# ---------------------------------------------------------------------------
# Config handling
# ---------------------------------------------------------------------------
def load_config(path: Path = CONFIG_FILE) -> dict[str, Any]:
    """Return the saved config mapping, or ``{}`` when unavailable/invalid."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    if not data.get("username") or not data.get("password"):
        return {}
    return data


def save_config(config: BotConfig, path: Path = CONFIG_FILE) -> None:
    """Save config atomically where possible with owner-only permissions."""
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(
        json.dumps(config.to_mapping(), indent=2) + "\n",
        encoding="utf-8",
    )
    _restrict_permissions(temporary)
    temporary.replace(path)
    _restrict_permissions(path)


def ask_config(path: Path = CONFIG_FILE) -> BotConfig:
    print()
    print("=" * 56)
    print("  FIRST TIME SETUP")
    print("  Please enter your Instagram login details.")
    print("  (Your password stays on YOUR device — it is saved")
    print("   only to the hidden file ~/.ig_bot_config.json)")
    print("=" * 56)

    while True:
        username = input("Instagram username (without @): ").strip().lstrip("@")
        if username:
            break
        print("Please type your username.")

    while True:
        password = getpass.getpass("Instagram password: ")
        if password:
            break
        print("Please type your password.")

    print()
    print("Auto-reply message (press Enter to use the default):")
    print(f"  > {DEFAULT_AUTO_REPLY}")
    custom_message = input("Custom message (or Enter for default): ").strip()

    config = BotConfig(
        username=username,
        password=password,
        auto_reply=custom_message or DEFAULT_AUTO_REPLY,
    )
    try:
        save_config(config, path)
        print(f"\n>>> Saved! You can edit later by running: nano {path}")
    except OSError as exc:
        print(f"\n>>> Note: could not save config ({exc}); you'll be asked again next run.")
    return config


def reset_config(path: Path = CONFIG_FILE) -> bool:
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    except OSError:
        return False
    return True


def get_or_ask_config(path: Path = CONFIG_FILE) -> BotConfig:
    saved = load_config(path)
    if saved:
        try:
            return BotConfig.from_mapping(saved)
        except ValueError:
            pass
    return ask_config(path)


# ---------------------------------------------------------------------------
# Bot
# ---------------------------------------------------------------------------
class AutoReplyBot:
    """Small wrapper around an instagrapi client.

    Keeping the client and exception classes injectable makes the module safe
    to import in tests and CI without installing Instagram dependencies or
    prompting for credentials.
    """

    def __init__(
        self,
        config: BotConfig,
        client: Any,
        exceptions: Any,
        session_file: Path = SESSION_FILE,
    ) -> None:
        self.config = config
        self.client = client
        self.exceptions = exceptions
        self.session_file = session_file
        self.seen_threads: OrderedDict[str, None] = OrderedDict()

    def _remember(self, key: str) -> None:
        self.seen_threads[key] = None
        self.seen_threads.move_to_end(key)
        while len(self.seen_threads) > MAX_SEEN_THREADS:
            self.seen_threads.popitem(last=False)

    def save_session(self) -> None:
        try:
            dump_settings = getattr(self.client, "dump_settings", None)
            if callable(dump_settings):
                dump_settings(str(self.session_file))
            else:
                settings = self.client.get_settings()
                text = settings if isinstance(settings, str) else json.dumps(settings)
                self.session_file.write_text(text, encoding="utf-8")
            _restrict_permissions(self.session_file)
        except (OSError, TypeError, ValueError):
            pass

    def load_session(self) -> bool:
        if not self.session_file.exists():
            return False
        try:
            self.client.load_settings(str(self.session_file))
        except Exception:
            return False
        return True

    def login(self) -> None:
        if self.load_session():
            try:
                self.client.login(self.config.username, self.config.password)
                print(f"[ok] Logged in as @{self.config.username} (saved session).")
                return
            except Exception:
                print("[session] Saved session expired; logging in fresh...")

        try:
            self.client.login(self.config.username, self.config.password)
        except self.exceptions.TwoFactorRequired:
            code = input("[2fa] Enter the 6-digit code from SMS/Auth app: ").strip()
            self.client.login(
                self.config.username,
                self.config.password,
                verification_code=code,
            )
        except self.exceptions.ChallengeRequired:
            print("[challenge] Instagram needs a security check.")
            print("            Open Instagram app -> 'Was this you?' -> Approve it.")
            input("            Press Enter AFTER you approved, then I'll continue...")
            try:
                self.client.login(self.config.username, self.config.password)
            except Exception as exc:
                print(f"[login] Challenge retry failed: {type(exc).__name__}: {exc}")
                print("         Run with --reset to re-enter your details:")
                print("              python ig_bot.py --reset")
                raise SystemExit(1) from exc
        except Exception as exc:
            print(f"[login] {type(exc).__name__}: {exc}")
            print("         -> Wrong password/2FA code? Run with --reset to re-enter:")
            print("              python ig_bot.py --reset")
            raise SystemExit(1) from exc

        self.save_session()
        print(f"[ok] Logged in as @{self.config.username}!")

    def reply_loop(self) -> None:
        config = self.config
        print()
        print("=" * 62)
        print("  Mohit's IG Auto-Reply is LIVE  (Ctrl+C to stop)")
        preview = config.auto_reply[:80]
        suffix = "..." if len(config.auto_reply) > 80 else ""
        print(f"  Reply message    : {preview}{suffix}")
        print(f"  New threads only : {config.only_new_threads}")
        print(f"  Check interval   : {config.poll_interval}s")
        print("  To change login later, run:  python ig_bot.py --reset")
        print("=" * 62)
        print()

        while True:
            try:
                threads = self.client.direct_threads(amount=20)
                for thread in threads:
                    messages = getattr(thread, "messages", None)
                    if not messages:
                        continue

                    last = messages[0]
                    key = f"{thread.id}:{last.id}"
                    if key in self.seen_threads:
                        continue
                    self._remember(key)

                    if str(getattr(last, "user_id", "")) == str(self.client.user_id):
                        continue
                    if config.only_new_threads and len(messages) != 1:
                        continue

                    sender_name = "someone"
                    for user in getattr(thread, "users", []) or []:
                        if str(getattr(user, "pk", "")) == str(last.user_id):
                            sender_name = str(getattr(user, "username", sender_name))
                            break

                    # Do not echo private DM contents into terminal logs.
                    print(f"[dm] New DM from @{sender_name}")
                    try:
                        self.client.direct_send(config.auto_reply, thread_ids=[thread.id])
                        print("     -> Auto-reply sent.")
                    except Exception as exc:
                        print(f"     !! Could not send reply: {exc}")

                time.sleep(config.poll_interval)
            except self.exceptions.PleaseWaitFewMinutes:
                print("[rate] Instagram asked us to slow down; sleeping 10 minutes...")
                time.sleep(600)
            except self.exceptions.LoginRequired:
                print("[auth] Session expired; logging back in...")
                try:
                    self.login()
                except SystemExit:
                    raise
                except Exception:
                    time.sleep(60)
            except KeyboardInterrupt:
                print("\n[stop] Bot stopped. Goodbye!")
                break
            except Exception as exc:
                print(f"[error] {type(exc).__name__}: {exc}")
                time.sleep(30)


def create_bot(config: BotConfig) -> AutoReplyBot:
    """Install/import Instagram dependencies only when the bot is started."""
    ensure_deps()

    from instagrapi import Client
    from instagrapi.exceptions import (
        ChallengeRequired,
        LoginRequired,
        PleaseWaitFewMinutes,
        TwoFactorRequired,
    )

    client = Client()
    client.delay_range = [config.delay_min, config.delay_max]
    exceptions = SimpleNamespace(
        ChallengeRequired=ChallengeRequired,
        LoginRequired=LoginRequired,
        PleaseWaitFewMinutes=PleaseWaitFewMinutes,
        TwoFactorRequired=TwoFactorRequired,
    )
    return AutoReplyBot(config, client, exceptions)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="jarvis-ig",
        description="Polite, low-volume Instagram DM auto-reply bot.",
    )
    parser.add_argument(
        "-r",
        "--reset",
        action="store_true",
        help="clear saved login info and ask for fresh details",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.reset:
        reset_config()
        print(">>> Cleared saved login info. Will ask for fresh details.")

    print("=" * 62)
    print("   MOHIT's IG AUTO-REPLY BOT   (Termux / Phone / PC)")
    print("=" * 62)

    config = get_or_ask_config()
    bot = create_bot(config)
    bot.login()
    bot.reply_loop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
