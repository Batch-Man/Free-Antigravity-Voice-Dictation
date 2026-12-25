# Version Log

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
