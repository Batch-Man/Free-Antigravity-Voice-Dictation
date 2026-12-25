#!/usr/bin/env python3
"""
Configuration Manager for Antigravity Voice Dictation.
Clean, minimalistic settings for Right Alt Antigravity CLI (and GUI) voice dictation.
"""

import os
import sys
import json
import tempfile

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SRC_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
USER_CONFIG_DIR = os.path.expanduser("~/.config/antigravity_voice")
os.makedirs(USER_CONFIG_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(USER_CONFIG_DIR, "config.json")
FALLBACK_CONFIG_FILE = os.path.join(PROJECT_ROOT, "config", "config.json")

DEFAULT_PROMPTS_FILE = os.path.join(USER_CONFIG_DIR, "recent_prompts.txt")
DEFAULT_DIRECT_NOTES_FILE = os.path.join(USER_CONFIG_DIR, "direct_notes.md")
STATE_JSON_PATH = os.path.join(USER_CONFIG_DIR, "prompts.json")
TELEMETRY_JSON_PATH = os.path.join(USER_CONFIG_DIR, "telemetry.json")

DEFAULT_CONFIG = {
    "target_mode": "cli",
    "cli_window_title_regex": r"anti[\s_-]?gravity[\s_-]?cli",
    "antigravity_window_class": "antigravity.antigravity",
    "duck_audio": True,
    "ducked_volume_percent": 15,
    "default_normal_volume_percent": 37,
    "watchdog_timeout_seconds": 200.0,
    "debounce_right_alt_seconds": 0.35,
    "enable_wpm_achievement": True,
    "achievement_duration_seconds": 2.2,
    "save_recent_prompts": True,
    "max_saved_prompts": 5,
    "prompts_file": DEFAULT_PROMPTS_FILE,
    "export_to_obsidian": False,
    "prompts_file_obsidian": "",
    "export_to_desktop": False,
    "prompts_file_desktop": "",
    "direct_notes_file": DEFAULT_DIRECT_NOTES_FILE,
    "safety_countdown_seconds": 10,
    "audible_feedback_volume": 85,
    "enable_animations": True,
    "enable_realtime_typing": False,
    "enable_cinematic_dimming": True,
    "dimmer_opacity_percent": 98,
    "use_embedded_cli": True,
    "agy_args": ["--dangerously-skip-permissions", "--mode", "auto"],
    "theme_mode": "dark"
}

def load_config() -> dict:
    config = DEFAULT_CONFIG.copy()
    target_path = CONFIG_FILE if os.path.exists(CONFIG_FILE) else FALLBACK_CONFIG_FILE
    if os.path.exists(target_path):
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                config.update(loaded)
        except Exception as e:
            print(f"[Config] Warning: Failed to parse {target_path}: {e}", file=sys.stderr)
    return config

def save_config(new_config: dict) -> bool:
    try:
        os.makedirs(USER_CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(new_config, f, indent=2)
        return True
    except Exception as e:
        print(f"[Config] Error saving {CONFIG_FILE}: {e}", file=sys.stderr)
        return False

_cfg = load_config()

TARGET_MODE = _cfg.get("target_mode", "cli")
CLI_WINDOW_TITLE_REGEX = _cfg.get("cli_window_title_regex", r"anti[\s_-]?gravity[\s_-]?cli")
ANTIGRAVITY_WINDOW_CLASS = _cfg.get("antigravity_window_class", "antigravity.antigravity")
DUCK_AUDIO = bool(_cfg.get("duck_audio", True))
DUCKED_VOLUME_PERCENT = int(_cfg.get("ducked_volume_percent", 15))
DEFAULT_NORMAL_VOLUME = int(_cfg.get("default_normal_volume_percent", 37))
WATCHDOG_TIMEOUT_SECONDS = float(_cfg.get("watchdog_timeout_seconds", 200.0))
DEBOUNCE_RIGHT_ALT_SECONDS = float(_cfg.get("debounce_right_alt_seconds", 0.35))

# Gamification & WPM Achievement settings
ENABLE_WPM_ACHIEVEMENT = bool(_cfg.get("enable_wpm_achievement", True))
ACHIEVEMENT_DURATION_SECONDS = float(_cfg.get("achievement_duration_seconds", 2.2))

# Rolling prompt history settings
SAVE_RECENT_PROMPTS = bool(_cfg.get("save_recent_prompts", True))
MAX_SAVED_PROMPTS = int(_cfg.get("max_saved_prompts", 5))
PROMPTS_FILE = _cfg.get("prompts_file", DEFAULT_PROMPTS_FILE)
EXPORT_TO_OBSIDIAN = bool(_cfg.get("export_to_obsidian", False))
PROMPTS_FILE_OBSIDIAN = _cfg.get("prompts_file_obsidian", "")
EXPORT_TO_DESKTOP = bool(_cfg.get("export_to_desktop", False))
PROMPTS_FILE_DESKTOP = _cfg.get("prompts_file_desktop", "")
DIRECT_NOTES_FILE = _cfg.get("direct_notes_file") or DEFAULT_DIRECT_NOTES_FILE
SAFETY_COUNTDOWN_SECONDS = int(_cfg.get("safety_countdown_seconds", 10))
AUDIBLE_FEEDBACK_VOLUME = int(_cfg.get("audible_feedback_volume", 85))
ENABLE_ANIMATIONS = bool(_cfg.get("enable_animations", True))
ENABLE_REALTIME_TYPING = bool(_cfg.get("enable_realtime_typing", False))
ENABLE_CINEMATIC_DIMMING = bool(_cfg.get("enable_cinematic_dimming", True))
DIMMER_OPACITY_PERCENT = int(_cfg.get("dimmer_opacity_percent", 98))
USE_EMBEDDED_CLI = bool(_cfg.get("use_embedded_cli", True))
AGY_ARGS = list(_cfg.get("agy_args", ["--dangerously-skip-permissions", "--mode", "auto"]))

def _get_runtime_dir() -> str:
    if hasattr(os, "getuid"):
        run_user = f"/run/user/{os.getuid()}"
        if os.path.exists(run_user) and os.access(run_user, os.W_OK):
            return run_user
    return tempfile.gettempdir()

RUNTIME_DIR = _get_runtime_dir()
STATE_FILE = os.path.join(RUNTIME_DIR, "antigravity_voice_state.json")
DAEMON_PORT_LOCK = 49281
DEVTOOLS_PORT_FILE = os.path.expanduser("~/.config/Antigravity/DevToolsActivePort")
