#!/usr/bin/env python3
"""
Prompt History Manager for Antigravity Voice Dictation.
Maintains a clean rolling history of recent dictation prompts strictly inside
the project user config directory (~/.config/antigravity_voice/recent_prompts.txt)
unless Obsidian/Desktop export is explicitly enabled in config.json.

Formatted with human-readable timestamps, horizontal dividers, and WPM stats.
"""

import os
import json
import time
import shutil
from datetime import datetime
from typing import List, Dict, Optional

try:
    from config import (
        STATE_JSON_PATH,
        TELEMETRY_JSON_PATH,
        PROMPTS_FILE,
    )
except ImportError:
    USER_CONFIG_DIR = os.path.expanduser("~/.config/antigravity_voice")
    STATE_JSON_PATH = os.path.join(USER_CONFIG_DIR, "prompts.json")
    TELEMETRY_JSON_PATH = os.path.join(USER_CONFIG_DIR, "telemetry.json")
    PROMPTS_FILE = os.path.join(USER_CONFIG_DIR, "recent_prompts.txt")

# Legacy fallback migration
LEGACY_STATE_JSON = os.path.expanduser("~/.config/antigravity_voice_prompts.json")
LEGACY_TELEMETRY_JSON = os.path.expanduser("~/.config/antigravity_voice_telemetry.json")

def format_word_scale(count: int) -> str:
    """Formats word counts using memory-style scale: raw, K, M, G."""
    n = max(0, int(count))
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}G"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _infer_file_start_date(path: str) -> str:
    """Returns earliest known date (YYYY-MM-DD) from file birth time (ext4 stat -c %W / st_birthtime) or mtime."""
    import subprocess
    try:
        st = os.stat(path)
        ts = getattr(st, "st_birthtime", None)
        if not ts and hasattr(os, "uname"):
            try:
                out = subprocess.check_output(["stat", "-c", "%W", path], stderr=subprocess.DEVNULL, timeout=1.0).decode().strip()
                birth = int(out)
                if birth > 0:
                    ts = birth
            except Exception:
                pass
        return datetime.fromtimestamp(ts or st.st_mtime).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


class PromptHistoryManager:
    def __init__(
        self,
        max_prompts: int = 5,
        prompts_file: Optional[str] = None,
        obsidian_path: Optional[str] = None,
        desktop_path: Optional[str] = None
    ):
        self.max_prompts = max_prompts
        self.prompts_file = prompts_file or PROMPTS_FILE
        self.obsidian_path = obsidian_path
        self.desktop_path = desktop_path
        self.state_file = STATE_JSON_PATH
        self.telemetry_file = TELEMETRY_JSON_PATH

        # Migrate legacy files if needed
        self._migrate_legacy_files()

    def _migrate_legacy_files(self):
        try:
            if not os.path.exists(self.state_file) and os.path.exists(LEGACY_STATE_JSON):
                os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
                shutil.copy2(LEGACY_STATE_JSON, self.state_file)
            if not os.path.exists(self.telemetry_file) and os.path.exists(LEGACY_TELEMETRY_JSON):
                os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)
                shutil.copy2(LEGACY_TELEMETRY_JSON, self.telemetry_file)
        except Exception:
            pass

    def record_telemetry(self, wpm: int, word_count: int) -> tuple:
        """
        Maintains the clean running average of user's WPM.
        Returns: (delta: int, new_average: int, is_new_record: bool, prev_best: int, new_best: int, 0, rank_title: str).
        """
        if wpm <= 0:
            return (0, 0, False, 0, 0, 0, "")

        data = {"average_wpm": 0.0, "last_wpm": 0, "total_sessions": 0, "last_updated": ""}
        if os.path.exists(self.telemetry_file):
            try:
                with open(self.telemetry_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data.update(loaded)
            except Exception:
                pass

        prev_avg = float(data.get("average_wpm", 0.0))

        if prev_avg > 0:
            delta = int(round(wpm - prev_avg))
            new_avg = round((prev_avg + float(wpm)) / 2.0, 1)
        else:
            delta = 0
            new_avg = float(wpm)

        total_sessions = int(data.get("total_sessions", 0)) + 1
        prev_best = int(data.get("best_wpm", 0))
        new_best = max(prev_best, int(wpm))
        total_words = max(0, int(data.get("total_words", 0))) + max(0, int(word_count))
        started_at = str(data.get("started_at", "")).strip() or (
            _infer_file_start_date(self.telemetry_file) if os.path.exists(self.telemetry_file)
            else datetime.now().strftime("%Y-%m-%d")
        )
        data["average_wpm"] = new_avg
        data["best_wpm"] = new_best
        data["total_words"] = total_words
        data["started_at"] = started_at
        data["last_wpm"] = int(wpm)
        data["last_words"] = int(word_count)
        data["total_sessions"] = total_sessions
        data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)
            with open(self.telemetry_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[PromptHistory] Warning saving telemetry: {e}", flush=True)

        return (delta, int(round(new_avg)), int(wpm) > prev_best and prev_best > 0, prev_best, new_best, 0, "")

    def load_telemetry(self) -> Dict:
        """Returns persisted telemetry with safe defaults and computed days_active."""
        data: Dict = {
            "average_wpm": 0.0,
            "best_wpm": 0,
            "last_wpm": 0,
            "last_words": 0,
            "total_words": 0,
            "total_sessions": 0,
            "avg_initiation_seconds": 0.0,
            "started_at": "",
            "last_updated": "",
        }
        if os.path.exists(self.telemetry_file):
            try:
                with open(self.telemetry_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data.update(loaded)
            except Exception:
                pass
            if not str(data.get("started_at", "")).strip():
                data["started_at"] = _infer_file_start_date(self.telemetry_file)
        else:
            data["started_at"] = datetime.now().strftime("%Y-%m-%d")

        try:
            start_dt = datetime.strptime(str(data["started_at"])[:10], "%Y-%m-%d").date()
            data["days_active"] = max(1, (datetime.now().date() - start_dt).days + 1)
        except Exception:
            data["days_active"] = 1
        # Never show 0 total_words when a real last_words count is already recorded
        if int(data.get("total_words", 0)) == 0 and int(data.get("last_words", 0)) > 0:
            data["total_words"] = int(data["last_words"])
        return data

    def record_initiation_time(self, duration_sec: float) -> float:
        """
        Records the duration from initiation to verified speech listening.
        Calculates new average: (prev_average + current_duration) / 2.0.
        Saves the single average number directly to telemetry.json on disk.
        Returns: new running average initiation time in seconds.
        """
        if duration_sec <= 0.1 or duration_sec > 20.0:
            return self.get_average_initiation_time()

        data = {}
        if os.path.exists(self.telemetry_file):
            try:
                with open(self.telemetry_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
            except Exception:
                pass

        prev_avg = float(data.get("avg_initiation_seconds", 0.0))
        if prev_avg < 0.2:
            new_avg = round(float(duration_sec), 2)
        else:
            new_avg = round((prev_avg + float(duration_sec)) / 2.0, 2)

        data["avg_initiation_seconds"] = new_avg
        data.pop("initiation_history", None)  # Clean up legacy array

        try:
            os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)
            with open(self.telemetry_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[PromptHistory] Warning saving initiation telemetry: {e}", flush=True)

        return new_avg

    def get_average_initiation_time(self) -> float:
        """Returns the single persisted average initiation time from disk (default 2.0s)."""
        if os.path.exists(self.telemetry_file):
            try:
                with open(self.telemetry_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    avg = float(data.get("avg_initiation_seconds", 0.0))
                    if avg >= 0.2:
                        return avg
            except Exception:
                pass
        return 2.0

    def get_next_element_theme(self) -> str:
        """
        Cycles through all 11 active elemental themes strictly in series (one by one)
        without repeating until the entire cycle completes, then restarts.
        Persisted to disk to maintain deterministic cycling across daemon reloads.
        """
        themes = [
            "water",
            "fire",
            "air",
            "lightning",
            "cosmos",
            "flora",
            "supernova",
            "ice",
            "aurora",
            "prism",
            "radar",
            "singularity",
            "rain",
        ]
        data = {}
        if os.path.exists(self.telemetry_file):
            try:
                with open(self.telemetry_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
            except Exception:
                pass

        current_idx = int(data.get("theme_cycle_index", 0)) % len(themes)
        chosen_theme = themes[current_idx]
        data["theme_cycle_index"] = (current_idx + 1) % len(themes)

        try:
            os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)
            with open(self.telemetry_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

        return chosen_theme

    def load_prompts(self) -> List[Dict]:
        """Loads previous prompt entries from state JSON."""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return data[-self.max_prompts:]
            except Exception as e:
                print(f"[PromptHistory] Warning reading state: {e}", flush=True)
        return []

    def save_prompt(self, text: str, wpm: int = 0, word_count: int = 0) -> None:
        """Appends a new prompt, rotates out older ones past max_prompts, and formats output files."""
        clean_text = text.strip()
        if not clean_text:
            return

        if word_count <= 0:
            word_count = len(clean_text.split())

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        entry = {
            "timestamp": now_str,
            "wpm": int(wpm),
            "word_count": int(word_count),
            "text": clean_text
        }

        prompts = self.load_prompts()
        prompts.append(entry)
        # Keep strictly last N prompts
        if len(prompts) > self.max_prompts:
            prompts = prompts[-self.max_prompts:]

        # Save JSON state
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(prompts, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[PromptHistory] Warning saving state JSON: {e}", flush=True)

        # Generate Human-Readable Text Content
        rendered = self._render_document(prompts)

        # Primary storage: Project/User Config directory
        targets = [self.prompts_file]
        if self.obsidian_path:
            targets.append(self.obsidian_path)
        if self.desktop_path:
            targets.append(self.desktop_path)

        for target_path in targets:
            if not target_path:
                continue
            try:
                expanded = os.path.expanduser(target_path)
                os.makedirs(os.path.dirname(expanded), exist_ok=True)
                with open(expanded, "w", encoding="utf-8") as f:
                    f.write(rendered)
                print(f"[PromptHistory] Updated prompt history -> {expanded}", flush=True)
            except Exception as e:
                print(f"[PromptHistory] Warning writing to {target_path}: {e}", flush=True)

    def _render_document(self, prompts: List[Dict]) -> str:
        """Formats the list of prompts with timestamps, stats, and horizontal rules."""
        lines = [
            "================================================================================",
            "                        RECENT VOICE PROMPTS (LAST 5)",
            "================================================================================",
            f"Auto-maintained by Antigravity Voice Dictation | Total Prompts: {len(prompts)}/5",
            ""
        ]

        # Display newest prompt at top for instant convenience
        reversed_prompts = list(reversed(prompts))
        total = len(reversed_prompts)

        for idx, p in enumerate(reversed_prompts):
            p_num = total - idx
            ts = p.get("timestamp", "Unknown time")
            wpm = p.get("wpm", 0)
            wc = p.get("word_count", 0)
            txt = p.get("text", "")

            wpm_badge = f"{wpm} WPM" if wpm > 0 else "N/A"

            lines.append("--------------------------------------------------------------------------------")
            lines.append(f"[Prompt {p_num}/{total}]  📅 {ts}  |  ⚡ {wpm_badge}  |  📝 {wc} words")
            lines.append("--------------------------------------------------------------------------------")
            
            # Format multi-line prompt text cleanly
            for p_line in txt.split("\n"):
                lines.append(f"> {p_line}")
            lines.append("")

        return "\n".join(lines).strip() + "\n"

# Default shared singleton instance
prompt_history = PromptHistoryManager()
