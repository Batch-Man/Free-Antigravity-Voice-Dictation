#!/usr/bin/env python3
"""
Base Platform Adapter Interface for Antigravity Voice Dictation.
Clean interface for Right Alt voice dictation and Right Ctrl + Right Alt Universal Bridge.
"""

from abc import ABC, abstractmethod
from typing import Optional, Tuple

class PlatformAdapter(ABC):
    """Abstract contract for operating system window and audio interactions."""

    def find_cli_window(self) -> Optional[Tuple[str, str, str]]:
        return None

    def ensure_cli_focused(self) -> bool:
        return False

    def send_f5(self) -> None:
        pass

    def send_escape(self) -> None:
        pass

    def release_stuck_xtest_modifiers(self) -> None:
        pass

    def is_embedded_cli_active(self) -> bool:
        return False

    def prewarm(self) -> None:
        pass

    def is_recording_active(self) -> bool:
        """Checks if hardware/system microphone recording process is currently active."""
        return False

    def get_active_window_id(self) -> Optional[int]:
        return None

    def focus_window_id(self, win_id: int) -> bool:
        return False

    def get_terminal_prompt_text(self) -> str:
        return ""

    def get_terminal_status_text(self) -> str:
        """Returns the status text below the terminal prompt divider."""
        return ""

    def is_terminal_transcribing(self) -> bool:
        """Checks if terminal status indicates active transcription."""
        return False

    def is_terminal_no_speech_detected(self) -> bool:
        """Checks if terminal shows 'No speech detected' above or in prompt area."""
        return False

    def is_terminal_recording(self) -> bool:
        """Checks if terminal status or system process confirms active microphone recording."""
        return False

    def is_terminal_recording_or_starting(self) -> bool:
        """Checks if terminal status indicates recording or connecting/starting."""
        return self.is_terminal_recording()

    def clear_terminal_prompt(self, already_focused: bool = False) -> None:
        pass

    def get_terminal_snapshot(self) -> dict:
        """Default single-pass snapshot delegating to existing adapter methods."""
        prompt_text = self.get_terminal_prompt_text()
        status_text = self.get_terminal_status_text()
        is_recording = self.is_terminal_recording()
        is_starting = self.is_terminal_recording_or_starting() and not is_recording
        return {
            "readable": bool(prompt_text or status_text or is_recording or is_starting),
            "prompt_text": prompt_text,
            "status_text": status_text,
            "is_recording": is_recording,
            "is_starting": is_starting,
            "is_transcribing": self.is_terminal_transcribing(),
            "is_no_speech": self.is_terminal_no_speech_detected(),
        }

    def copy_to_clipboard(self, text: str) -> None:
        pass

    def snapshot_clipboard(self):
        """Captures current clipboard (text or binary) for safe later restoration."""
        if hasattr(self, "get_clipboard_text"):
            return ("text", self.get_clipboard_text())
        return None

    def restore_clipboard(self, snapshot) -> None:
        """Restores a snapshot previously returned by snapshot_clipboard()."""
        if snapshot and snapshot[0] == "text":
            self.copy_to_clipboard(snapshot[1])

    def paste_clipboard(self) -> None:
        pass

    def paste_bullet_transcription(self, origin_window: Optional[int] = None, already_focused: bool = False) -> None:
        """Sends Shift+Enter, types '> ', and pastes the transcribed text."""
        self.paste_clipboard()

    def type_text(self, text: str, win_id: Optional[int] = None) -> bool:
        """Types text directly into the focused or specified window in real-time."""
        return False

    def backspace(self, count: int, win_id: Optional[int] = None) -> bool:
        """Sends backspace keypresses to erase characters in the focused or specified window."""
        return False

    def ensure_antigravity_focused(self) -> bool:
        return False

    def prepare_antigravity_prompt_field(self) -> None:
        pass

    def send_antigravity_ctrl_m(self) -> None:
        pass

    @abstractmethod
    def get_master_volume(self) -> Optional[int]:
        pass

    @abstractmethod
    def set_master_volume(self, percent: int) -> None:
        pass

    def get_playing_music_players(self) -> list:
        """Returns list of currently playing music players (MPRIS bus names)."""
        return []

    def pause_music_players(self, player_names: Optional[list] = None) -> list:
        """Pauses active music players and returns list of paused player names."""
        return []

    def resume_music_players(self, player_names: list) -> None:
        """Resumes previously paused music players."""
        pass

    def get_active_microphone_name(self) -> str:
        """Returns the human-friendly name of the currently active default input microphone."""
        return "Default Microphone"
        return "Microphone"
