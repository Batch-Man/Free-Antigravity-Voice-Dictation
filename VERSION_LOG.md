# Version Log

4-part date-based versioning (`YYYY.MM.DD.N`) per `Project_Protocol.md`.

## 2026.12.30.1 — True Running Mean WPM, Atomic Telemetry & Audit Fixes
- Fixed `average_wpm` and `avg_initiation_seconds` in `src/prompt_history.py` from 50%-weighted EMA `(prev + curr) / 2` to true incremental mean (`prev + (curr - prev) / n`) tracked by `wpm_sessions` / `initiation_sessions` so the average stops whipping around after thousands of sessions.
- Replaced duplicated non-atomic `telemetry.json` writes across `src/prompt_history.py` and `src/hud.py` branding counters with a single `flock` + temp-file + `os.replace` `update_telemetry()` helper that refuses to overwrite lifetime stats on corrupt JSON.
- Fixed CLI-mode 7-tuple unpack bug (`src/main.py`), extracted shared `_persist_turn()` helper, captured `origin_window` before cold-starting the CLI host, guarded `_turn_start_time > 0` in `_freeze_turn_duration()`, added `SIGTERM`/`SIGINT`/`atexit` cleanup, and read live WPM achievement config in `stop_cli_dictation()`.
- Removed dead imports (`Pango`, `time`), duplicate `self.air_*` init in `src/hud.py`, dead `shift_ctrl_combo` tracking, and fixed theme count docstring (`13`) and hardcoded prompt header count (`self.max_prompts`).

## 2026.12.28.2 — Binary/Image Clipboard Restore & Configurable Countdown
- Added `snapshot_clipboard()` / `restore_clipboard()` in `platforms/base.py` and `platforms/linux.py` (`xclip -t TARGETS`) to preserve **images and non-text MIME items** (`image/png`, `image/jpeg`, `image/webp`, `image/gif`, `image/bmp`, `text/uri-list`, file URIs, raw bytes up to 25 MB).
- Updated **Quick Recall** and restore log labels to follow the user's configured `safety_countdown_seconds` instead of hardcoded `10s`.

## 2026.12.28.1 — Clipboard Restore & Copy-Safety Fix
- Fixed nested-scope global bug where `_saved_previous_clipboard_text = None` inside `_restore_clipboard()` / `_restore_clipboard_recall()` never cleared the module-level variable, causing stale clipboard overwrites minutes later on the next `Right Alt` press.
- Added unified `_restore_saved_clipboard()` that clears globals immediately, restores even empty clipboards cleanly, and **skips restoring if you copied something new** during the countdown.

## 2026.12.26.13 — Double-Escape CLI Prompt Clear Fix
- Added shared `_force_clear_cli_prompt()` using verified **double-Escape** in Antigravity CLI so pressing `Escape` during dictation (or live-typing stop / fresh start) cleanly wipes single- and multi-line leftover text instead of leaking into the next session.
- Keeps single `clear_terminal_prompt()` only as a last-resort fallback if text still remains after 3 verified Escape passes.

## 2026.12.26.12 — Redesigned About Tab & Kvc Credits
- Redesigned **About** tab using the `Stats` card grid protocol with warmer, human-first copy.
- Flipped **Keyboard Shortcuts** table so the **action/description sits on the left** and the **shortcut pill sits on the right** (including `Click HUD / Ctrl + Alt + M` for mute).
- Updated **Credits** to feature **Kvc**, `Batch-Man.com`, a clickable link to *My Journey – From Nobody to Kvc*, and thanks to Google for the Google AI Pro trial.

## 2026.12.26.11 — Time Saved Lead Card & Smart Span/Session Scaling
- Promoted **`Time Saved`** to the main KPI card value with `X talking` underneath.
- Added `format_span_smart(days)` (`days` -> `mos` -> `yrs` -> `dec`) for `Active Span`.
- Formatted `Total Sessions` using `K`/`M`/`G` scale with 1 decimal to match `Total Words`.

## 2026.12.26.10 — Simplify Stats Layout
- Removed the redundant 4-column `By Hand / Fast Typing / Saved` banner card below the 3×2 KPI grid; `Time Spent` + `time saved` stays clean inside the KPI grid.

## 2026.12.26.9 — 3×2 KPI Grid, Time Spent/Saved & 20 Achievements
- Balanced KPI scorecard to a symmetrical **3×2 grid** by adding **`Time Spent`** (`min` / `hrs` / `days` / `wks` / `mos` / `yrs` auto-scaling).
- Added a dedicated **`Time Saved`** comparison card showing real speaking time vs hand-typing at **45 WPM** (average) and **80 WPM** (fast).
- Expanded **Achievements** from 8 to **20** milestones across sessions, words, speaking speed, active span, and time saved.

## 2026.12.26.8 — Whole-Dollar Savings, Sessions Card & Click-to-Mute Docs
- Switched `Money Saved` to whole-dollar billed months (`ceil(days / 30) * monthly_cost`, e.g. 49 days = 2 months = `$30`), with zero duplicated metrics across KPI cards.
- Gave `Total Sessions` its own KPI card (with invocations/day), added words/day on `Total Words`, and cleaned `Active Span` to show days + start date only.
- Upgraded `Speed vs Typing` bars with multiplier badges (`3.8×`, `6.3×`) and gradient fills; updated calculator copy to `"Wispr Flow Pro pricing as of December 2026: $15/mo."`
- Documented **click the HUD to mute/unmute** across `README.md`, About tab, and `batch-man.com` draft `#7872`.

## 2026.12.26.7 — Stats Scorecard, Achievements & Savings Calculator
- Added **Stats** tab (`src/settings_gui.py`) with 2×2 KPI scorecard (`Total Words` in `K`/`M`/`G`, `Money Saved`, `Best Speed`, `Active Span`), editable monthly subscription cost calculator (default `$15/mo` Wispr Flow Pro), pace comparison bars (`1.10×` headroom), 8-milestone Achievements grid (`X/8 unlocked`), and `ui-ux-pro-designer` polish pass after critic review.
- Extended `PromptHistoryManager` (`src/prompt_history.py`) to accumulate `total_words`, keep `best_wpm`, infer real ext4 `started_at` birth date, and never contradict `last_words`.
- Updated `batch-man.com` draft article to Dark Mode screenshots only and removed light-mode references.

## 2026.12.26.6 — 4-Part Versioning, Dark Mode Contrast, Emojis & Credits
- Switched version format from hyphenated `YYYY-MM-DD.N` to 4-part dot notation `YYYY.MM.DD.N`.
- Restored emojis across Settings tabs, theme toggle, history badges, and save/arm status labels.
- Sharpened Dark Mode card backgrounds, outer borders, row dividers, and section headers for clear visual separation.
- Added concise Credits thanking Google for the Google AI Pro trial in `README.md` and the About tab.

## 2026.12.26.5 — Interactive Sign-In Popup & Stale Process Cleanup
- When headless `agy` is confirmed signed out (`>= 4s` without `>` prompt + `? for shortcuts`), stops the stale background `agy` process (no auto-respawn loop) and shows an interactive `Open Terminal` / `Later` dialog (cross-platform: Linux `zenity`/terminal, macOS `Terminal.app`, Windows `cmd /k`). Next `Right Alt` press spawns a fresh headless `agy` automatically.

## 2026.12.26.4 — Eliminate False Signed-Out Notifications
- Fixed `EmbeddedCliServer._read_text_gtk()` so it checks for the real CLI input prompt (`>`) + `? for shortcuts` footer first (preventing dictated text containing `"not signed in"` from ever triggering a login alert), matches the exact signed-out screen (`"you are currently not signed in"` AND `"select login method"`), and waits 4s before notifying.

## 2026.12.26.3 — Auto-Restart Signed-Out Headless `agy`
- `EmbeddedCliClient.ensure_running()` now automatically restarts `agy` whenever `ping` reports `needs_login: true` and returns `false` instead of falsely logging `ready=True`. After signing in via any terminal, the next `Right Alt` press picks up the new login automatically.

## 2026.12.26.2 — Boot Auth & Signed-Out `agy` Detection
- Added `XAUTHORITY=%h/.Xauthority` and `PATH=%h/.local/bin:...` to `systemd/antigravity_voice.service` and `install.py` to prevent cold-boot `MIT-MAGIC-COOKIE` failure.
- Added signed-out `agy` detection (`needs_login: true` in `ping`, clear journal log, one-time desktop alert) so headless CLI never fails silently when Google login expires.

## 2026.12.26.1 — Cleaned Settings, HUD-Matched UI/UX & Auto-Install Prompt
- Removed obsolete/dead config keys (`target_mode`, `cli_window_title_regex`, `enable_animations`, `enable_cinematic_dimming`, `dimmer_opacity_percent`, `export_to_obsidian`, `prompts_file_obsidian`, `export_to_desktop`, `prompts_file_desktop`, `DEVTOOLS_PORT_FILE`) and synced `config/config.example.json`.
- Removed the dead Screen Dimming radio/slider from Settings; made `main.py` honor `safety_countdown_seconds` and `enable_wpm_achievement` live.
- Rebuilt `src/settings_gui.py` CSS with one shared `CSS_BASE` + HUD-matched dark/light token sets, readable typography (`22/14/13/12px`), WCAG AA contrast, proper Linux/Windows window controls, and live service status check.
- Updated `install.py` to detect `agy` and prompt Yes/No before installing (without editing `~/.bashrc`), refreshed `README.md`, added `.github/ISSUE_TEMPLATE/`, `CONTRIBUTING.md`, and `SECURITY.md`.

## v2.0.0 — Embedded Headless Engine & Polish
**Before (v1.x):** Switched workspaces via `wmctrl -s` to a visible fullscreen terminal, flashed a 954-line fullscreen black dimmer, sent `F5` via `xdotool --clearmodifiers` (risking stuck `Ctrl`/`Shift`), polled text via AT-SPI (`425-1381 ms` cold), and printed boxes for Hindi/Punjabi.

**Now (v2.0.0):**
- **Headless `Vte-2.91` host (Linux):** Runs `agy` invisibly inside `Gtk.OffscreenWindow` over a `0600` `flock`-locked Unix socket. Zero workspace switching, zero focus stealing, `~150-170 ms` start (~14-30x faster).
- **Atomic X11 injector:** Replaced all `xdotool key --clearmodifiers` calls with paired `libXtst`/`libXi` `XTest` (`0/150` stuck-modifier leaks in stress tests).
- **Lightweight HUD (`-712` net lines):** Removed the 954-line fullscreen dimmer & storms; kept 30 voice-reactive waveform animations (`parec` RMS), 13 sequential elemental capsule themes, and a clearly visible `260`-particle Thanos-snap shatter close (`0.85 s`) with audio cue.
- **Multilingual + Apple-smooth typing:** Crisp `Ubuntu` for ASCII English + HarfBuzz-shaped Hindi (`Lohit Devanagari`) and Punjabi (`Lohit Gurmukhi`); constant-WPM typing with micro fade-in, upward glide, damped scroll, left-edge dissolve, and gliding cursor.
- **UX upgrades:** Startup speed pill (`Xs ±Y%`) beside `Alt` badge (`10 s`), silent `Escape` (archives to local history, no paste/popup), instant optimistic `<1 ms` mute toggle, tightened click/scroll hit-box, monotonic timer, local-only prompt history, and persistent rare branding morph (`POWERED BY ANTIGRAVITY` → `CREATED BY Kvc` → `www.batch-man.com`).
- **Audio cleanup:** Removed 9 unused legacy `.wav` files (`1.15 MB` → `128 KB`).
- **Cross-platform:** Unified `PlatformAdapter` contract (Linux/macOS/Windows auto-detect) and added `requirements.txt` with OS markers + AI agent install guide.
