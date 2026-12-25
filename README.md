# Free Antigravity Voice Dictation

![Version](https://img.shields.io/badge/version-2.0.0-0ea5e9)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-10b981)
![License](https://img.shields.io/badge/license-MIT-f59e0b)

A free, lightweight alternative to paid voice dictation tools like Wispr Flow — built for everyday computers that cannot run heavy local AI models.

![Voice Dictation Demo](docs/demo.gif)

## Why Use This?
- **Talking beats typing:** Most people type around **40–50 WPM** (fast typists peak near **80 WPM**). Speaking easily clears **150–200+ WPM** — in real daily use here, it has logged **2,422 sessions** averaging **201 WPM** (peak **285 WPM**).
- **100% free & light on hardware:** No monthly subscription, no GPU, and no giant local speech models eating your RAM.
- **Works in any app:** Talk while writing emails, notes, code, or chats — it pastes cleanly right where you need it.
- **Instant & out of your way:** Pops up a small floating HUD when you talk, stays on your current screen, and dissolves away when you're done.

## One Simple Rule
- You can click anywhere or read other windows while talking.
- Just make sure your **cursor is inside the text box when you finish**, so the final text pastes into the right spot.

## Keyboard Shortcuts
| Shortcut | What It Does |
|---|---|
| `Right Alt` *(or `Alt + Shift`)* | Start or finish dictation (pastes into active text box) |
| `Right Ctrl` *(while listening)* | Finish listening and paste |
| `Ctrl + Alt` | Live typing directly under your cursor as you speak |
| `Super + Alt` *(or `Ctrl + Alt + N`)* | Save a quick voice note |
| `Ctrl + Alt + M` | Mute / unmute mic (or click the HUD) |
| `Escape` *(while listening)* | Cancel cleanly — saves to history, pastes nothing |
| `Ctrl + Shift + S` | Open Settings & Recent Prompts |

## Quick Install
```bash
git clone https://github.com/Batch-Man/Free-Antigravity-Voice-Dictation.git
cd Free-Antigravity-Voice-Dictation
cp config/config.example.json config/config.json
pip install -r requirements.txt
python3 install.py
```

On Linux (Debian / Ubuntu / Linux Mint), install the system packages first:
```bash
sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-vte-2.91 \
  xdotool wmctrl xclip pulseaudio-utils
```

## Under the Hood *(Optional)*
- **OS auto-detect:** Works across Linux, macOS, and Windows via `src/platforms/`.
- **Zero window switching on Linux:** Runs `agy` headlessly inside an embedded `Vte-2.91` widget (`~0.15 s` start, auto-applies `agy_args` from config without editing `~/.bashrc`).
- **Safe input handling:** Uses paired X11 `XTest` calls so `Ctrl`/`Shift` never stay stuck.
- **Local history:** Keeps your recent prompts strictly on your own machine (`~/.config/antigravity_voice/recent_prompts.txt`).
- See [VERSION_LOG.md](VERSION_LOG.md) and [requirements.txt](requirements.txt) for details and the AI agent install guide.
