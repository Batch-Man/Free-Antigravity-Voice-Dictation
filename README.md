# Antigravity Voice Dictation

![Version](https://img.shields.io/badge/version-2.0.0-0ea5e9)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-10b981)
![Engine](https://img.shields.io/badge/engine-Vte--2.91%20Headless-6366f1)
![License](https://img.shields.io/badge/license-MIT-f59e0b)

Fast, lightweight global voice dictation daemon with a floating Dynamic Island HUD.

![Antigravity Voice Dictation Demo](docs/demo.gif)

## How It Works
- Runs `agy` headlessly inside an invisible embedded `Vte-2.91` terminal on Linux (`src/embedded_cli.py`).
- Sends `F5`, `Escape`, and prompt-clear bytes straight to the PTY over a private `0600` Unix socket.
- Reads live text directly from the VTE viewport (no workspace switching, no AT-SPI, no focus stealing).
- Pastes formatted output (`> text`) into your active window using atomic `libXtst`/`libXi` XTest chords (zero stuck `Ctrl`/`Shift`).
- Auto-detects Linux, macOS, or Windows via `src/platforms/` (headless embedded `Vte-2.91` is Linux-only; macOS/Windows use native adapters).

## Features & Benefits
- **Instant start:** `~150-170 ms` trigger-to-connecting (no workspace jump, no screen dimmer flash).
- **Apple-smooth HUD:** Constant-WPM letter-by-letter drawer typing with micro fade-in, smooth scroll, and gliding cursor.
- **Multilingual fonts:** Crisp `Ubuntu` for English plus HarfBuzz-shaped Hindi (`Lohit Devanagari`) and Punjabi (`Lohit Gurmukhi`).
- **Live reactive visuals:** 30 voice-reactive waveform animations (`parec` RMS), 13 sequential elemental capsule themes, and a Thanos-snap shatter close animation.
- **Startup speed badge:** Shows initiation time (`Xs ±Y%`) beside the `Alt` badge for `10 s`.
- **Silent Escape:** Saves captured text to local history without pasting or showing an error popup, then shatters closed.
- **Instant mute & local privacy:** Optimistic `<1 ms` click-to-mute (tight hit-box; outside clicks/scroll pass through) and local-only history (`~/.config/antigravity_voice/recent_prompts.txt`).
- **Rare branding morph:** Occasionally morphs the top pill (`POWERED BY ANTIGRAVITY` → `CREATED BY Kvc` → `www.batch-man.com`).

## Hotkeys
| Shortcut | Action |
|---|---|
| `Right Alt` *(or `Alt + Shift`)* | Start/stop dictation & auto-paste `> text` |
| `Right Control` *(during listening)* | Stop listening & paste |
| `Control + Alt` | Live real-time streaming typing |
| `Super + Alt` *(or `Ctrl + Alt + N`)* | Direct note capture |
| `Ctrl + Alt + M` | Toggle microphone mute |
| `Escape` *(during listening)* | Silent save to history + shatter close (no paste) |
| `Ctrl + Shift + S` | Open Settings & Prompt Dashboard |

## Basic Requirements
- **OS:** Linux (X11/Xorg; recommended for full headless `Vte-2.91`), macOS, or Windows.
- **Python:** 3.10+ (`pip install -r requirements.txt`).
- **CLI:** `agy` installed and authenticated on `PATH` (or `~/.local/bin/agy`).
- **Linux system packages:**
  ```bash
  sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-vte-2.91 \
    xdotool wmctrl xclip pulseaudio-utils fonts-lohit-deva fonts-lohit-guru
  ```
- **No visible terminal needed on Linux:** Embedded mode runs `agy` headlessly. Only legacy mode (`"use_embedded_cli": false`) needs a fullscreen `Antigravity CLI` window.

## Quick Install
```bash
git clone <your-github-repo-url> Antigravity_Voice_Dictation
cd Antigravity_Voice_Dictation
cp config/config.example.json config/config.json
pip install -r requirements.txt
python3 install.py
```

## Notes
- See [VERSION_LOG.md](VERSION_LOG.md) for the before/after summary and current version (`v2.0.0`).
- See [requirements.txt](requirements.txt) for per-OS package markers and the AI agent install guide.
