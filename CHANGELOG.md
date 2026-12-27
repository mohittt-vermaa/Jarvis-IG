# Changelog

All notable changes to **Jarvis-IG** are documented here. Versioning follows [SemVer](https://semver.org/): `MAJOR.MINOR.PATCH`.

---

## [Unreleased]

### Changed
- Modernized the codebase for Python 3.10+ with typed, validated configuration,
  side-effect-free imports, `argparse` CLI handling, owner-only credential/session
  file permissions where supported, and bounded seen-thread memory.
- Added `pyproject.toml`, Ruff configuration, EditorConfig, GitHub Actions CI,
  Dependabot, and offline unit tests.

### Fixed
- Added the missing `time` import used by the polling loop.
- Session saving now uses instagrapi's settings dump API when available.
- A failed login retry after an Instagram challenge is now reported instead of
  being treated as a successful login.
- Private DM contents are no longer echoed into terminal logs.

## [1.1.0] — 2026-09-17

### Added
- 🧠 **Interactive first-time setup** — the bot now prompts for username, password, and custom auto-reply message directly in the terminal. No more editing config blocks in nano.
- 💾 Credentials are saved to `~/.ig_bot_config.json` and reused on subsequent runs.
- 🔁 `--reset` / `-r` CLI flag to wipe saved credentials and re-run the setup flow (useful for switching accounts or fixing a mistyped password).
- 📦 **Auto-install missing dependencies** on first run: `typing_extensions`, `PySocks`, `pycryptodomex`, `pydantic<2`, `instagrapi==2.1.2`.
- ⚠️ Clear error messages when Pillow is missing, with Termux-specific guidance (`pkg install python-pillow`).
- 📝 Full English README with badges, quick-start (3-command Termux install), PC setup, disclaimer, troubleshooting table, roadmap, and license.
- 🗂️ Added `CHANGELOG.md` (this file) and `.gitignore` protecting credentials.

### Fixed
- 🐛 Fixed `ModuleNotFoundError: No module named 'typing_extensions'` crash on Termux Python 3.13 — module is now auto-installed on first run.
- 🐛 Pin `pydantic<2` so `pydantic-core` (which requires a Rust compiler) is never pulled in — fixes Termux build failures caused by `instagrapi`'s pydantic v2 dependency.
- 🐛 Added Termux-compatible Pillow install instructions (use system package `python-pillow`, not `pip install pillow`, to avoid C compile errors).
- 🔧 Removed the `pip install --upgrade pip` step from setup instructions (blocked by Termux and unnecessary).

### Changed
- 📦 Pinned `instagrapi==2.1.2` for Termux/Python-3.13 compatibility.
- 🎨 Default auto-reply message polished to sound natural: *"Hey! Thanks for messaging me. This is Mohit's auto-reply bot — I'll get back to you personally very soon!"*
- ⏱️ Default polling interval set to **20 seconds** (was 15s) and action delay range to **4–12 seconds** for safer, more human-like behaviour.
- 🗂️ Project re-homed into its own standalone repository `mohittt-vermaa/Jarvis-IG` (removed from portfolio repo).

---

## [1.0.0] — 2026-09-16 (initial internal release, not publicly announced)

### Added
- ✅ Core auto-reply loop: polls recent DM threads, sends one auto-reply to brand-new incoming DMs.
- ✅ 2FA and Instagram challenge support.
- ✅ Session saving/loading to avoid repeated logins.
- ✅ Human-like random action delays.
- ✅ Rate-limit handling (auto-sleep 10 minutes on "Please wait a few minutes").
- ✅ Separate PC + Termux versions using `.env` / config blocks.
- ✅ Default polite short auto-reply.
