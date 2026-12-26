# Free Antigravity Voice Dictation

![Tested on](https://img.shields.io/badge/tested%20on-Linux%20Mint-87cf3e)
![Version](https://img.shields.io/badge/version-2026.12.26.11-0ea5e9)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-f59e0b)

A free, lightweight alternative to paid voice dictation tools — built for everyday low-spec PCs that cannot run heavy local voice AI models. Powered by **Google Antigravity**.

![Voice Dictation Demo](docs/demo.gif)

## Why Use This?
- **Faster than typing:** Most people type **40–50 WPM** (fast typists peak near **80 WPM**). Real daily use here logged **2,422 sessions** averaging **201 WPM** (peak **285 WPM**).
- **Free & low-spec friendly:** No subscription, no GPU, no heavy local model eating RAM.
- **Works in any app:** Emails, notes, code, chats — pastes cleanly where your cursor sits.
- **Out of your way:** Small floating HUD, no window switching on Linux, dissolves when done.
- **Click the HUD to mute:** Tap directly on the floating HUD while speaking to pause/mute your mic (or press `Ctrl + Alt + M`).
- **Built-in Stats scorecard:** Tracks total words & sessions (`K`/`M`/`G`), active span, time saved vs typing, 20 achievements, and whole-dollar savings vs paid plans (`$15/mo`).

## Requirements
- **Python 3.10+**
- **Google Antigravity CLI (`agy`)** + Google account *(installer asks Yes/No to install it automatically if missing)*
- **Currently tested on Linux Mint (X11).** macOS and Windows adapters exist in `src/platforms/` but need community testing.

## Quick Install

**1. Linux only (Debian / Ubuntu / Linux Mint) — run first:**
```bash
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-vte-2.91 \
  xdotool wmctrl xclip pulseaudio-utils zenity
```

**2. Clone, install & start (all OS):**
```bash
git clone https://github.com/Batch-Man/Free-Antigravity-Voice-Dictation.git
cd Free-Antigravity-Voice-Dictation
pip install -r requirements.txt
python3 install.py
```

If `agy` is missing, `install.py` asks permission before installing it. First time using `agy`? Run `agy` once to sign in with Google.

## One Simple Rule
Click or read anywhere while talking — just leave your **cursor inside the text box when you finish** so the text pastes in the right spot.

## Keyboard Shortcuts
| Shortcut | Action |
|---|---|
| `Right Alt` *(or `Alt + Shift`)* | Start or finish dictation & paste |
| `Right Ctrl` *(while listening)* | Finish & paste immediately |
| `Ctrl + Alt` | Live typing under your cursor |
| `Super + Alt` *(or `Ctrl + Alt + N`)* | Save a quick voice note |
| `Ctrl + Alt + M` | Mute / unmute mic (or click the HUD) |
| `Escape` *(while listening)* | Cancel silently (saves to local history) |
| `Ctrl + Shift + S` | Open Settings & Recent Prompts |

## Report a Bug or Suggest a Feature
Found a bug or want something improved? [Open an Issue](https://github.com/Batch-Man/Free-Antigravity-Voice-Dictation/issues/new/choose).

Include your OS, desktop environment, and short steps to reproduce. For security issues, see [SECURITY.md](SECURITY.md).

## Credits
Thanks to **Google** for offering the **Google AI Pro trial** — this entire project was built with it and made everyday voice dictation possible on low-spec hardware.

## Links
- [VERSION_LOG.md](VERSION_LOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [requirements.txt](requirements.txt) · [LICENSE](LICENSE)
- Local config & history stay on your machine: `~/.config/antigravity_voice/`
