# Free Antigravity Voice Dictation

![Tested on](https://img.shields.io/badge/tested%20on-Linux%20Mint-87cf3e)
![Version](https://img.shields.io/badge/version-2026.12.26.13-0ea5e9)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-f59e0b)

A free, lightweight alternative to paid voice dictation tools — built for everyday low-spec PCs that cannot run heavy local voice AI models. Powered by **Google Antigravity**.

![Voice Dictation Demo](docs/demo.gif)

## Why Use This?
- **Faster than typing:** Most people type **40–50 WPM** (fast typists peak near **80 WPM**). Real daily use here has logged **2.5K sessions** with a **285 WPM** peak.
- **Free & low-spec friendly:** No subscription, no GPU, no heavy local model eating RAM.
- **Works in any app:** Emails, notes, code, chats — pastes cleanly where your cursor sits.
- **Click the HUD to mute:** Tap directly on the floating HUD while speaking to pause/mute your mic (or press `Ctrl + Alt + M`).
- **Built-in Stats scorecard:** Tracks total words & sessions (`K`/`M`/`G`), active span, time saved vs typing, 20 achievements, and whole-dollar savings vs paid plans (`$15/mo`).

## Screenshots
| Stats Scorecard | Achievements (20 Milestones) |
|---|---|
| ![Stats Scorecard](docs/screenshots/stats_dark.png) | ![Achievements](docs/screenshots/stats_ach_dark.png) |

| Settings | About & Shortcuts |
|---|---|
| ![Settings](docs/screenshots/settings_dark.png) | ![About](docs/screenshots/about_dark.png) |

![Credits & Shortcuts](docs/screenshots/about_credits_dark.png)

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
| What It Does | Shortcut |
|---|---|
| Dictate & paste into active text box | `Right Alt` *(or `Alt + Shift`)* |
| Finish immediately while listening | `Right Ctrl` |
| Live typing under your cursor | `Ctrl + Alt` |
| Save a quick voice note | `Super + Alt` *(or `Ctrl + Alt + N`)* |
| Mute / unmute mic mid-thought | `Click HUD` / `Ctrl + Alt + M` |
| Cancel silently (keeps local history) | `Escape` *(while listening)* |
| Open Settings, Prompts, Stats & About | `Ctrl + Shift + S` |

## Report a Bug or Suggest a Feature
Found a bug or want something improved? [Open an Issue](https://github.com/Batch-Man/Free-Antigravity-Voice-Dictation/issues/new/choose).

Include your OS, desktop environment, and short steps to reproduce. For security issues, see [SECURITY.md](SECURITY.md).

## Credits
- **Created by Kvc** — [Batch-Man.com](https://www.batch-man.com) · [My Journey – From Nobody to Kvc](https://batch-man.com/from-nobody-to-kvc/)
- Special thanks to **Google** for offering the **Google AI Pro trial** — this entire project was built with it.

## Links
- [VERSION_LOG.md](VERSION_LOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [requirements.txt](requirements.txt) · [LICENSE](LICENSE)
- Local config, stats & history stay on your machine: `~/.config/antigravity_voice/`
