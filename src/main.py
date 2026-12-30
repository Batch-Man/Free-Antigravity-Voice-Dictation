#!/usr/bin/env python3
"""
Antigravity Voice Dictation Engine & Global Daemon
--------------------------------------------------
Multi-Mode Voice Dictation with Hardware-Synced Dynamic Island HUD:
1. [Right Alt] (Single Tap):
   Universal Voice Bridge -> Auto-Shield Focus Switches -> Auto-Fade Shroud on Listen ->
   HUD Word Stream -> Staged Transcribing on Dark Shroud -> Auto-Paste Bullet (> ) into Active Window.
2. [Right Ctrl] (Single Tap):
   Universal Real-Time Streaming Dictation -> Direct Live Typing under Cursor into Active Window.
3. [Right Ctrl + Right Alt] (Combo):
   Direct Antigravity CLI Dictation -> Focus 'Antigravity CLI' -> Duck Audio to 15% -> Hardware F5.
4. [Right Shift + Right Ctrl] (Combo):
   Preferences & Prompt Dashboard GUI (macOS Sequoia Obsidian Control Center).

State & Sync Guarantees:
- Reality-Checked Toggling: Always queries actual audio recording state (arecord)
  before toggling to ensure 100% synchronization. Never gets inverted.
- Hardware-Level F5: Injected via pynput XTestFakeKeyEvent directly into the X11
  server event stream to bypass XSendEvent/VTE synthetic input filtering.
- Dynamic Island HUD: Floating obsidian glass overlay with particle destruction physics.
- Safety Watchdog: Auto-restores volume & closes recording if abandoned.
"""

import sys
import os
import time
from datetime import datetime
import json
import threading
import atexit
import signal
import subprocess
import socket
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from live_typer import SmoothLiveTyper, compute_missing_tail
from config import (
    ANTIGRAVITY_WINDOW_CLASS,
    DUCK_AUDIO,
    DUCKED_VOLUME_PERCENT,
    DEFAULT_NORMAL_VOLUME,
    AUDIBLE_FEEDBACK_VOLUME,
    WATCHDOG_TIMEOUT_SECONDS,
    DEBOUNCE_RIGHT_ALT_SECONDS,
    STATE_FILE,
    DAEMON_PORT_LOCK,
    PROJECT_ROOT,
    ENABLE_WPM_ACHIEVEMENT,
    ACHIEVEMENT_DURATION_SECONDS,
    SAVE_RECENT_PROMPTS,
    MAX_SAVED_PROMPTS,
    DIRECT_NOTES_FILE,
    load_config
)

SRC_DIR = os.path.join(PROJECT_ROOT, "src")

from prompt_history import PromptHistoryManager

# Stores recent prompts locally in ~/.config/antigravity_voice/recent_prompts.txt
prompt_history = PromptHistoryManager(max_prompts=MAX_SAVED_PROMPTS)

from platforms import get_platform_adapter

adapter = get_platform_adapter(antigravity_window_class=ANTIGRAVITY_WINDOW_CLASS)

execution_lock = threading.Lock()
watchdog_lock = threading.Lock()
watchdog_timer = None
_clipboard_restore_stop_event = threading.Event()
_clipboard_restore_thread: Optional[threading.Thread] = None
_error_dismiss_stop_event = threading.Event()
_error_dismiss_thread: Optional[threading.Thread] = None
_close_live_stop_event = threading.Event()
_close_note_stop_event = threading.Event()
_saved_previous_clipboard = None
_saved_dictated_clipboard_text: Optional[str] = None
_lock_socket = None
_prompt_active_lock = threading.Lock()
_hud_lock = threading.Lock()

# Universal HUD Subprocess reference
hud_process: Optional[subprocess.Popen] = None

def _send_hud_cmd(cmd: str) -> None:
    """Thread-safe helper to send a single-line command to the active HUD subprocess."""
    with _hud_lock:
        if hud_process and hud_process.poll() is None and hud_process.stdin:
            try:
                hud_process.stdin.write(f"{cmd}\n".encode("utf-8"))
                hud_process.stdin.flush()
            except Exception:
                pass

# Real-Time Direct Typing State
_realtime_typed_text = ""
_realtime_typing_success = False
_is_realtime_active = False
_is_initiating = False
_is_finalizing_bridge = False
_suppress_synthetic_until = 0.0

def suppress_synthetic(duration: float = 0.25) -> None:
    """Suppresses synthetic xdotool modifier key events in pynput for a short window."""
    global _suppress_synthetic_until
    _suppress_synthetic_until = max(_suppress_synthetic_until, time.time() + duration)

# Acoustic Feedback Configuration
SOUNDS_DIR = os.path.join(PROJECT_ROOT, "sounds")

def play_sound(sound_name: str) -> None:
    """Plays acoustic audio feedback asynchronously honoring AUDIBLE_FEEDBACK_VOLUME."""
    if AUDIBLE_FEEDBACK_VOLUME <= 0:
        return
    wav_path = os.path.join(SOUNDS_DIR, f"{sound_name}.wav")
    if not os.path.exists(wav_path):
        return
    pa_vol = int(65536 * max(0, min(100, AUDIBLE_FEEDBACK_VOLUME)) / 100.0)

    def _worker():
        try:
            player = "/usr/bin/paplay" if os.path.exists("/usr/bin/paplay") else "pw-play"
            args = [player, f"--volume={pa_vol}", wav_path] if player.endswith("paplay") else [player, wav_path]
            subprocess.run(args, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"[Sound] Failed to play {sound_name}: {e}", flush=True)

    threading.Thread(target=_worker, daemon=True).start()

# Continuous recording status monitor during universal dictation
_recording_monitor_stop_event = threading.Event()
_recording_monitor_thread: Optional[threading.Thread] = None

_turn_start_time = 0.0
_speech_start_time: Optional[float] = None
_speech_last_active_time: Optional[float] = None
_active_speaking_seconds: float = 0.0
_recording_start_time: float = 0.0
_last_poll_time: float = 0.0
_frozen_turn_duration: Optional[float] = None

def _freeze_turn_duration() -> float:
    """Freezes and returns the effective active speaking duration for the current turn."""
    global _frozen_turn_duration
    if _frozen_turn_duration is None:
        now = time.time()
        if _active_speaking_seconds > 0.8:
            _frozen_turn_duration = _active_speaking_seconds
        elif _speech_last_active_time and _speech_start_time:
            _frozen_turn_duration = max(_speech_last_active_time - _speech_start_time + 0.3, 1.2)
        elif _speech_start_time:
            _frozen_turn_duration = max(now - _speech_start_time, 1.2)
        elif _turn_start_time > 0:
            _frozen_turn_duration = max(now - _turn_start_time, 1.2)
        else:
            _frozen_turn_duration = 1.2
    return _frozen_turn_duration

def calculate_turn_wpm(word_count: int) -> int:
    """Calculates stabilized speaking speed (WPM) for the current dictation turn.
    Excludes transcription wait time and damps thinking pauses."""
    global _frozen_turn_duration, _active_speaking_seconds, _speech_start_time, _speech_last_active_time
    if word_count <= 0:
        return 0
    duration = _frozen_turn_duration if _frozen_turn_duration and _frozen_turn_duration > 0.5 else max(_active_speaking_seconds, 1.2)
    wpm = int(round((word_count / (duration / 60.0))))
    return max(15, min(350, wpm))

def _persist_turn(text: str, wpm: int, word_count: int, log_tag: str) -> tuple:
    """Saves recent prompt (if enabled) and records WPM telemetry atomically.
    Returns (delta_wpm, avg_wpm)."""
    live_cfg = load_config()
    if bool(live_cfg.get("save_recent_prompts", SAVE_RECENT_PROMPTS)):
        try:
            prompt_history.save_prompt(text, wpm=wpm, word_count=word_count)
        except Exception as e:
            print(f"[{log_tag}] Error saving prompt history: {e}", flush=True)
    try:
        telem = prompt_history.record_telemetry(wpm, word_count)
        if telem and len(telem) >= 2:
            return (int(telem[0]), int(telem[1]))
    except Exception as e:
        print(f"[{log_tag}] Error recording telemetry: {e}", flush=True)
    return (0, 0)

_live_typer = None

def _recording_status_watcher(saved_volume, origin_window, is_realtime: Optional[bool] = None):
    """Continuously polls the terminal status bar and prompt text during dictation.
    Streams real-time live word counts to the HUD during active speech,
    performs direct real-time typing into the origin window when enabled,
    and detects recording completion or auto-timeout instantly without lag."""
    global _speech_start_time, _speech_last_active_time, _active_speaking_seconds, _last_poll_time, _recording_start_time
    global _realtime_typed_text, _realtime_typing_success, _is_realtime_active, _live_typer

    if is_realtime is not None:
        _is_realtime_active = bool(is_realtime)
    else:
        cfg = load_config()
        _is_realtime_active = bool(cfg.get("enable_realtime_typing", False))
    _realtime_typed_text = ""
    _realtime_typing_success = False

    if _is_realtime_active:
        _live_typer = SmoothLiveTyper(target_wpm=210, adapter=adapter, win_id=origin_window)
    else:
        _live_typer = None

    poll_interval = 0.04 if _is_realtime_active else 0.15
    print(f"[Watcher] Started responsive live-counter & recording monitor ({poll_interval}s interval, realtime_typing={_is_realtime_active})...", flush=True)
    time.sleep(0.20)

    last_live_text = ""
    _last_poll_time = time.time()
    watcher_start_time = _last_poll_time
    non_recording_since: Optional[float] = None
    non_recording_polls = 0

    while not _recording_monitor_stop_event.is_set():
        if _recording_monitor_stop_event.wait(poll_interval):
            break

        state = get_state()
        if not state.get("is_dictating", False):
            break

        now = time.time()
        dt = (now - _last_poll_time) if _last_poll_time > 0 else poll_interval
        _last_poll_time = now

        # Single-pass AT-SPI snapshot per poll (eliminates 3-4x redundant IPC calls)
        snap = adapter.get_terminal_snapshot()

        # 1. Real-time live word & char count updates while user is speaking
        current_prompt = snap["prompt_text"].strip()
        if current_prompt and current_prompt != last_live_text:
            if _speech_start_time is None:
                _speech_start_time = now
                if _recording_start_time > 0:
                    initial_speaking = min(now - _recording_start_time, len(current_prompt.split()) * 0.38)
                    _active_speaking_seconds = max(_active_speaking_seconds, initial_speaking)
            _speech_last_active_time = now
            last_live_text = current_prompt
            w_cnt = len(current_prompt.split())
            c_cnt = len(current_prompt)
            update_hud_live_counts(w_cnt, c_cnt)

            if not _is_realtime_active:
                update_hud_stream_text(current_prompt)
            else:
                # Direct real-time typing into active origin window letter-by-letter at 140 WPM
                try:
                    prefix_len = 0
                    min_len = min(len(_realtime_typed_text), len(current_prompt))
                    while prefix_len < min_len and _realtime_typed_text[prefix_len] == current_prompt[prefix_len]:
                        prefix_len += 1

                    backspaces = len(_realtime_typed_text) - prefix_len
                    delta = current_prompt[prefix_len:]

                    # Safety guard: only allow small backspaces (max 8 chars for immediate typo/prefix correction)
                    # NEVER allow large backspaces during live speech!
                    if backspaces > 8:
                        backspaces = 0
                        delta = compute_missing_tail(_realtime_typed_text, current_prompt)

                    if (backspaces > 0 or delta) and _live_typer:
                        _live_typer.enqueue_delta(backspaces, delta)
                        _realtime_typed_text = current_prompt
                        _realtime_typing_success = True
                    elif backspaces > 0 or delta:
                        if backspaces > 0:
                            adapter.backspace(backspaces, win_id=origin_window)
                        if delta:
                            adapter.type_text(delta, win_id=origin_window)
                        _realtime_typed_text = current_prompt
                        _realtime_typing_success = True
                except Exception as e:
                    print(f"[RealTime] Error during live typing: {e}", flush=True)

        # Accumulate speech duration strictly during active speech:
        if _speech_start_time is not None:
            time_since_speech = now - (_speech_last_active_time or now)
            if time_since_speech < 0.8:
                _active_speaking_seconds += dt
            # When speech stops / muted / thinking (waveform is flat), 100% exclude passive time!

        # 2. Check if recording is still active
        if snap["is_recording"]:
            non_recording_since = None
            non_recording_polls = 0
        else:
            status_text = snap["status_text"]

            # Do not abort while CLI is still connecting/starting (capped at 6.0s grace from watcher start)
            if snap["is_starting"] and (now - watcher_start_time < 6.0):
                non_recording_since = None
                non_recording_polls = 0
                continue

            # If AT-SPI returned unreadable/empty text, trust active audio capture process so we never kill a live session
            if not snap["readable"] and adapter.is_recording_active():
                non_recording_since = None
                non_recording_polls = 0
                continue

            # Require time-based debounce (>= 0.35s and >= 2 polls) to ignore transient terminal redraws
            if non_recording_since is None:
                non_recording_since = now
                non_recording_polls = 1
                continue
            non_recording_polls += 1
            if (now - non_recording_since) < 0.35 or non_recording_polls < 2:
                continue

            print(f"[Watcher] Detected recording auto-stopped in CLI (status: '{status_text}'). Finalizing immediately...", flush=True)
            _recording_monitor_stop_event.set()

            def _auto_finalize():
                if not execution_lock.acquire(timeout=5.0):
                    return
                try:
                    s = get_state()
                    if s.get("is_dictating", False):
                        if s.get("mode") == "universal":
                            stop_universal_dictation(saved_volume, origin_window)
                        else:
                            stop_cli_dictation(saved_volume)
                finally:
                    try:
                        execution_lock.release()
                    except RuntimeError:
                        pass

            threading.Thread(target=_auto_finalize, daemon=True).start()
            break

    print("[Watcher] Status monitor exited.", flush=True)

def acquire_daemon_lock() -> bool:
    """Ensures a single daemon instance runs system-wide using a loopback TCP socket bind."""
    global _lock_socket
    try:
        _lock_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _lock_socket.bind(("127.0.0.1", DAEMON_PORT_LOCK))
        return True
    except (OSError, socket.error):
        print(f"[Daemon] Another instance is already active (Port {DAEMON_PORT_LOCK} in use). Exiting duplicate.", flush=True)
        return False

def update_hud_mic(mic_name: str) -> None:
    """Sends active microphone name to the HUD overlay."""
    _send_hud_cmd(f"mic:{mic_name}")

def update_hud_realtime(enabled: bool) -> None:
    """Notifies HUD whether real-time direct typing is active (collapses text preview)."""
    _send_hud_cmd(f"realtime:{1 if enabled else 0}")

def update_hud_theme(theme_name: str) -> None:
    """Updates the elemental animation theme in the active HUD overlay."""
    _send_hud_cmd(f"theme:{theme_name}")

def update_hud_dimming(enabled: bool) -> None:
    """Updates the cinematic screen dimming state in the active HUD overlay."""
    _send_hud_cmd(f"dimming:{1 if enabled else 0}")

def update_hud_dimmer_active(active: bool) -> None:
    """Smoothly activates (True) or dismisses (False) the cinematic screen dimmer overlay."""
    _send_hud_cmd(f"dimmer_active:{1 if active else 0}")

def update_hud_connecting(message: str = "Connecting...", expected_duration: float = 1.85) -> None:
    """Signals HUD that the speech bridge is establishing connection."""
    _send_hud_cmd(f"connecting:{message}:{expected_duration:.2f}")

def wait_hud_ready(proc: Optional[subprocess.Popen], timeout: float = 0.8) -> bool:
    """Waits for HUD to signal READY indicating screen dimmer and HUD window are painted."""
    if not proc or proc.poll() is not None or not proc.stdout:
        return False
    import select
    try:
        rlist, _, _ = select.select([proc.stdout], [], [], timeout)
        if rlist:
            line = proc.stdout.readline()
            return b"READY" in line
    except Exception:
        pass
    return False

def show_hud(mode_text="Right Alt to Finish") -> Optional[subprocess.Popen]:
    """Spawns or smoothly transitions the on-screen animated HUD overlay."""
    global hud_process, _clipboard_restore_stop_event, _error_dismiss_stop_event, _close_live_stop_event, _close_note_stop_event
    _clipboard_restore_stop_event.set()  # Disarm any ongoing pasted countdown thread immediately
    _error_dismiss_stop_event.set()      # Disarm any pending error dismiss thread immediately
    _close_live_stop_event.set()         # Disarm any pending live session auto-close thread immediately
    _close_note_stop_event.set()         # Disarm any pending note auto-close thread immediately

    cfg = load_config()
    is_rt = bool(cfg.get("enable_realtime_typing", False))
    embedded_mode = adapter.is_embedded_cli_active()
    is_dim = False

    # If HUD is already active (e.g. docked on taskbar), set dim mode BEFORE start: to prevent black flash
    if hud_process and hud_process.poll() is None and hud_process.stdin:
        try:
            hud_process.stdin.write(f"force_no_dim:{1 if embedded_mode else 0}\n".encode("utf-8"))
            hud_process.stdin.write(f"dim:{1 if is_dim else 0}\n".encode("utf-8"))
            hud_process.stdin.write(f"start:{mode_text}\n".encode("utf-8"))
            hud_process.stdin.flush()
            update_hud_anim_index(get_next_anim_idx())
            update_hud_mic(adapter.get_active_microphone_name())
            update_hud_realtime(is_rt)
            wait_hud_ready(hud_process, timeout=0.60)
            return hud_process
        except Exception:
            close_hud()

    hud_script = os.path.join(PROJECT_ROOT, "src", "hud.py")
    hud_cmd = [sys.executable, hud_script, mode_text]
    if embedded_mode:
        hud_cmd.append("--no-dim")
    try:
        hud_process = subprocess.Popen(
            hud_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL
        )
        wait_hud_ready(hud_process, timeout=1.0)
        update_hud_anim_index(get_next_anim_idx())
        update_hud_mic(adapter.get_active_microphone_name())
        update_hud_realtime(is_rt)
        update_hud_dimming(is_dim)
        return hud_process
    except Exception as e:
        print(f"[HUD] Failed to launch HUD: {e}", flush=True)
        return None

_achievement_anim_counter = 0

def append_to_direct_notes(transcribed_text: str, word_count: int = 0) -> bool:
    """
    Appends a timestamped direct voice note entry to the configured direct_notes_file in tabular format.
    Separates Date and Time into distinct columns. Excludes word count / WPM per user specification.
    """
    try:
        os.makedirs(os.path.dirname(DIRECT_NOTES_FILE), exist_ok=True)
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S IST")
        clean_text = transcribed_text.replace("\r\n", " ").replace("\n", " ").replace("|", "\\|").strip()
        if not os.path.exists(DIRECT_NOTES_FILE) or os.path.getsize(DIRECT_NOTES_FILE) == 0:
            header = (
                "# Direct Voice Notes — Quick Capture Log\n\n"
                "> Single source of truth for instant voice notes captured via Antigravity Voice Dictation.\n"
                "> Formatted for rapid AI consumption, daily triage, and automatic task routing.\n\n"
                "| Date | Time | Note |\n"
                "| :--- | :--- | :--- |\n"
            )
            with open(DIRECT_NOTES_FILE, "w", encoding="utf-8") as f:
                f.write(header)
        row = f"| {date_str} | {time_str} | {clean_text} |\n"
        with open(DIRECT_NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(row)
        print(f"[DirectNotes] Logged voice note to {DIRECT_NOTES_FILE}", flush=True)
        return True
    except Exception as e:
        print(f"[DirectNotes] Error logging voice note: {e}", flush=True)
        return False

def toggle_mic_mute_from_daemon():
    """Toggles microphone mute hardware/PipeWire-wide and notifies HUD."""
    global hud_process
    try:
        subprocess.run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"], check=False)
        out = subprocess.check_output(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"], text=True)
        is_muted = ("yes" in out.lower())
        print(f"[Daemon] Toggled microphone mute: is_muted={is_muted}", flush=True)
        _send_hud_cmd(f"mute:{1 if is_muted else 0}")
    except Exception as e:
        print(f"[Daemon] Error toggling mic mute: {e}", flush=True)

def update_hud_note_mode(is_note: bool = True):
    _send_hud_cmd(f"note_mode:{1 if is_note else 0}")

def get_next_anim_idx() -> int:
    global _achievement_anim_counter
    idx = _achievement_anim_counter % 30
    _achievement_anim_counter += 1
    return idx

def update_hud_anim_index(idx: int):
    """Sets active Wispr Flow waveform animation sequentially."""
    _send_hud_cmd(f"anim:{int(idx)}")

def update_hud_pasted(
    seconds_left: int = 5,
    wpm: int = 0,
    delta: int = 0,
    avg_wpm: int = 0,
    word_count: int = 0,
    anim_idx: Optional[int] = None,
    is_note: bool = False
):
    """Signals HUD that text is pasted/saved and shows docked confirmation with settled telemetry."""
    note_flag = 1 if is_note else 0
    _send_hud_cmd(f"pasted:{seconds_left}:{int(wpm)}:{int(delta)}:{int(avg_wpm)}:{int(word_count)}:{int(anim_idx or 0)}:{note_flag}")

def update_hud_typed(
    seconds_left: int = 3,
    wpm: int = 0,
    delta: int = 0,
    avg_wpm: int = 0,
    word_count: int = 0,
    anim_idx: Optional[int] = None
):
    """Signals HUD that text was typed directly in real-time under cursor."""
    _send_hud_cmd(f"typed:{seconds_left}:{int(wpm)}:{int(delta)}:{int(avg_wpm)}:{int(word_count)}:{int(anim_idx or 0)}:0")

def update_hud_retrying(message: str = "Retrying initiation..."):
    """Signals HUD to show retrying status with custom message."""
    _send_hud_cmd(f"retry:{message}")

def update_hud_error(message: str = "No Speech Detected"):
    """Signals HUD to show error status with custom message."""
    _send_hud_cmd(f"error:{message}")

def update_hud_transcribing(message: str = "Transcribing speech... Settling transcription..."):
    """Signals HUD to show transcribing status with optional custom message."""
    _send_hud_cmd(f"transcribe:{message}")

def update_hud_progress(value: float, stage: str = ""):
    """Signals HUD with real-time multi-stage pipeline progress (0.0 to 1.0)."""
    val_clamped = max(0.0, min(1.0, float(value)))
    _send_hud_cmd(f"progress:{val_clamped:.3f}:{stage}")

def update_hud_live_counts(word_count: int, char_count: int):
    """Sends real-time streaming word and character counts to HUD overlay during active listening."""
    _send_hud_cmd(f"live_counts:{word_count}:{char_count}")

def update_hud_counts(word_count: int, char_count: int):
    """Sends real-time streaming word and character counts to HUD overlay."""
    _send_hud_cmd(f"counts:{word_count}:{char_count}")

def update_hud_stream_text(text: str):
    """Sends real-time live transcribed text to the attached sub-HUD."""
    clean = text.replace("\n", " ").replace("\r", " ").strip()
    _send_hud_cmd(f"text:{clean}")

def close_hud(shatter: bool = True):
    """Closes the on-screen HUD overlay with a Thanos-snap shatter dissolve (kill fallback)."""
    global hud_process
    with _hud_lock:
        proc = hud_process
        hud_process = None
    if proc and proc.poll() is None:
        try:
            if proc.stdin:
                proc.stdin.write(b"shatter_close\n" if shatter else b"close\n")
                proc.stdin.flush()
            if shatter:
                try:
                    proc.wait(timeout=1.45)
                    return
                except subprocess.TimeoutExpired:
                    pass
            proc.terminate()
            try:
                proc.wait(timeout=0.6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=0.4)
        except Exception:
            pass

def handle_missing_cli():
    """Prompts user with a graphical confirmation dialog to launch Antigravity CLI if not active."""
    def _prompt():
        if not _prompt_active_lock.acquire(blocking=False):
            return
        try:
            cmd = [
                "zenity", "--question",
                "--title=Antigravity Voice Dictation",
                "--text=Antigravity CLI is not currently running in the background.\n\nWould you like to launch it now?",
                "--ok-label=Launch Antigravity CLI",
                "--cancel-label=Cancel",
                "--width=360"
            ]
            res = subprocess.run(cmd, check=False)
            if res.returncode == 0:
                print("[Daemon] User confirmed launch. Starting Antigravity CLI fullscreen in terminal...", flush=True)
                subprocess.Popen([
                    "gnome-terminal",
                    "--full-screen",
                    "--title=Antigravity CLI",
                    "--",
                    "bash", "-i", "-c", "agy; exec bash"
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                print("[Daemon] User cancelled launching Antigravity CLI.", flush=True)
        except Exception as e:
            print(f"[Daemon] Error displaying launch dialog: {e}", flush=True)
        finally:
            _prompt_active_lock.release()

    threading.Thread(target=_prompt, daemon=True).start()

def _watchdog_timeout():
    """Smart safety watchdog: auto-finalizes recording, extracts transcribed text, and pastes into origin window."""
    print("[Watchdog] Session reached threshold. Initiating smart auto-paste...", flush=True)
    _recording_monitor_stop_event.set()
    if not execution_lock.acquire(timeout=5.0):
        print("[Watchdog] execution_lock busy (finalization already in progress); skipping duplicate watchdog run.", flush=True)
        return
    try:
        state = get_state()
        mode = state.get("mode")
        saved_vol = state.get("saved_volume")
        origin_window = state.get("origin_window")

        if mode == "universal":
            print("[Watchdog] Finalizing universal dictation and auto-pasting speech...", flush=True)
            stop_universal_dictation(saved_vol, origin_window)
        else:
            if adapter.is_recording_active() or state.get("is_dictating", False):
                stop_cli_dictation(saved_vol)
    except Exception as e:
        print(f"[Watchdog] Error during smart timeout handling: {e}", flush=True)
    finally:
        execution_lock.release()

def arm_watchdog(timeout_seconds=WATCHDOG_TIMEOUT_SECONDS):
    global watchdog_timer
    with watchdog_lock:
        if watchdog_timer is not None:
            watchdog_timer.cancel()
        watchdog_timer = threading.Timer(timeout_seconds, _watchdog_timeout)
        watchdog_timer.daemon = True
        watchdog_timer.start()

def disarm_watchdog():
    global watchdog_timer
    with watchdog_lock:
        if watchdog_timer is not None:
            watchdog_timer.cancel()
            watchdog_timer = None

_EMPTY_STATE = {"is_dictating": False, "mode": None, "saved_volume": None, "origin_window": None}
_state_cache_lock = threading.Lock()
_state_cache: Optional[dict] = None

def get_state() -> dict:
    """Fast in-memory state lookup (zero disk JSON read per keystroke)."""
    global _state_cache
    with _state_cache_lock:
        if _state_cache is not None:
            if _state_cache.get("is_dictating") and (time.time() - _state_cache.get("timestamp", 0) > 300):
                _state_cache = dict(_EMPTY_STATE)
                threading.Thread(target=clear_state, daemon=True).start()
            return dict(_state_cache)
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
            if time.time() - data.get("timestamp", 0) > 300:
                clear_state()
                return dict(_EMPTY_STATE)
            with _state_cache_lock:
                _state_cache = dict(data)
            return data
    except Exception:
        pass
    with _state_cache_lock:
        _state_cache = dict(_EMPTY_STATE)
    return dict(_EMPTY_STATE)

def save_state(is_dictating: bool, mode: Optional[str], saved_volume: Optional[int], origin_window: Optional[int] = None, is_realtime: bool = False, is_note_mode: bool = False, paused_players: Optional[list] = None):
    global _state_cache
    try:
        data = {
            "is_dictating": is_dictating,
            "mode": mode,
            "saved_volume": saved_volume,
            "origin_window": origin_window,
            "is_realtime": is_realtime,
            "is_note_mode": is_note_mode,
            "paused_players": paused_players or [],
            "timestamp": time.time()
        }
        tmp_path = STATE_FILE + ".tmp"
        with open(tmp_path, "w") as f:
            json.dump(data, f)
        os.replace(tmp_path, STATE_FILE)
        with _state_cache_lock:
            _state_cache = dict(data)
    except Exception as e:
        print(f"[State] Error saving state: {e}", flush=True)

def clear_state(restore_audio: bool = True):
    global _state_cache
    with _state_cache_lock:
        _state_cache = dict(_EMPTY_STATE)
    try:
        adapter.release_stuck_xtest_modifiers()
        # Guarantee microphone source is safely unmuted on state cleanup
        subprocess.run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "0"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(STATE_FILE):
            if restore_audio:
                try:
                    with open(STATE_FILE, "r") as f:
                        s_data = json.load(f)
                    pp = s_data.get("paused_players", [])
                    if pp:
                        adapter.resume_music_players(pp)
                    sv = s_data.get("saved_volume")
                    if sv is not None:
                        adapter.set_master_volume(sv)
                except Exception:
                    pass
            os.remove(STATE_FILE)
    except Exception:
        pass

def wait_for_recording_active(timeout: float = 2.0) -> bool:
    """
    Actively probes Antigravity CLI status bar and hardware recording processes (arecord/pw-record)
    with sub-millisecond initial check and 20ms polling interval for blazing-fast initiation.
    Waits until CLI leaves 'Connecting...'/'Starting...' so watcher does not falsely abort.
    """
    def _is_truly_ready() -> bool:
        snap = adapter.get_terminal_snapshot()
        if snap["is_recording"]:
            return True
        if snap["is_starting"]:
            return False
        return adapter.is_recording_active()

    if _is_truly_ready():
        return True
    probe_start = time.time()
    while time.time() - probe_start < timeout:
        time.sleep(0.02)
        if _is_truly_ready():
            return True
    return False

# -------------------------------------------------------------
# Mode 1: Direct CLI Dictation (Right Alt alone)
# -------------------------------------------------------------
_consecutive_initiation_failures = 0

def show_initiation_failure_alert(mode_name: str = "Voice Dictation"):
    """Shows a non-blocking GUI warning dialog when speech recording fails to initialize repeatedly."""
    def _alert():
        try:
            cmd = [
                "zenity", "--warning",
                "--title=Antigravity Voice Dictation",
                f"--text=Recording failed to initialize after 2 attempts in Antigravity CLI.\n\nPlease repress the hotkey ({'Right Ctrl+Alt' if 'Universal' in mode_name else 'Right Alt'}) to try again.\n\nEnsure Antigravity CLI terminal is responsive and not busy running a command.",
                "--width=380"
            ]
            subprocess.run(cmd, check=False)
        except Exception:
            pass
    threading.Thread(target=_alert, daemon=True).start()

def robust_start_recording(max_attempts: int = 2, probe_timeout: float = 2.0, mode_hud_pill: str = "Alt") -> bool:
    """
    Attempts to initiate speech recording up to max_attempts times (default 2).
    Checks both terminal accessibility status line and hardware recording processes every 100ms.
    """
    for attempt in range(1, max_attempts + 1):
        # Before sending F5 on retry, double-check if recording actually just started!
        if attempt > 1:
            if adapter.is_terminal_recording() or adapter.is_recording_active():
                print(f"[Voice Init] SUCCESS: Recording verified active before retry attempt {attempt}.", flush=True)
                return True
            update_hud_retrying(f"Retrying... ({attempt}/{max_attempts})")
            play_sound("retry_attempt")
            time.sleep(0.15)

        adapter.ensure_cli_focused()
        time.sleep(0.015)
        suppress_synthetic(0.25)
        adapter.send_f5()
        update_hud_connecting("Initializing...")

        # Probing status every 20ms up to probe_timeout (2.0s)
        if wait_for_recording_active(timeout=probe_timeout):
            print(f"[Voice Init] SUCCESS: Recording verified on attempt {attempt}/{max_attempts}.", flush=True)
            return True

        # If CLI is still connecting/starting, extend wait without sending a duplicate F5 (which would cancel it)
        if adapter.is_terminal_recording_or_starting():
            print(f"[Voice Init] CLI still connecting/starting on attempt {attempt}/{max_attempts}; extending wait...", flush=True)
            if wait_for_recording_active(timeout=3.5):
                print(f"[Voice Init] SUCCESS: Recording verified after extended wait on attempt {attempt}/{max_attempts}.", flush=True)
                return True

        print(f"[Voice Init] Recording line not detected after {probe_timeout:.1f}s on attempt {attempt}/{max_attempts}.", flush=True)

    return False

def _restore_saved_clipboard(reason: str = "timer") -> None:
    """Restores the previous clipboard (text or binary/image) once, ONLY if the user hasn't copied something new."""
    global _saved_previous_clipboard, _saved_dictated_clipboard_text
    snapshot = _saved_previous_clipboard
    expected_text = _saved_dictated_clipboard_text
    _saved_previous_clipboard = None
    _saved_dictated_clipboard_text = None
    if snapshot is None:
        return
    try:
        if expected_text is not None:
            current_clip = adapter.get_clipboard_text()
            if current_clip != expected_text:
                print(f"[Clipboard] Skipping restore ({reason}): user copied new content.", flush=True)
                return
        adapter.restore_clipboard(snapshot)
        kind = snapshot[1] if snapshot[0] == "binary" else "text"
        print(f"[Clipboard] Restored previous clipboard ({kind}, {reason}).", flush=True)
    except Exception as e:
        print(f"[Clipboard] Restore warning ({reason}): {e}", flush=True)

def cancel_clipboard_countdown():
    """Safety helper to restore any pending previous clipboard content."""
    global _error_dismiss_stop_event
    _error_dismiss_stop_event.set()
    _restore_saved_clipboard(reason="cancelled")

def start_cli_dictation() -> bool:
    global _consecutive_initiation_failures, _turn_start_time, _speech_start_time, _speech_last_active_time, _active_speaking_seconds, _last_poll_time, _frozen_turn_duration, _recording_start_time
    cancel_clipboard_countdown()
    _turn_start_time = time.time()
    _recording_start_time = 0.0
    _speech_start_time = None
    _speech_last_active_time = None
    _active_speaking_seconds = 0.0
    _last_poll_time = 0.0
    _frozen_turn_duration = None
    print("[Voice Trigger] [START] Initiating direct Antigravity CLI dictation...", flush=True)
    # Show active HUD immediately so user sees immediate visual feedback
    show_hud("Right Ctrl+Alt to Finish")
    avg_init = prompt_history.get_average_initiation_time()
    update_hud_connecting("Connecting to voice engine...", expected_duration=avg_init)

    # Calm un-rushed focus shroud entrance: 0.38s dimmer fade + 0.12s CPU settle hold
    time.sleep(0.38)
    time.sleep(0.12)

    if not adapter.find_cli_window():
        print("[Voice Trigger] Antigravity CLI window not found.", flush=True)
        update_hud_retrying("CLI Window Not Found")
        time.sleep(1.0)
        close_hud()
        handle_missing_cli()
        return False

    if not adapter.ensure_cli_focused():
        print("[Voice Trigger] Antigravity CLI window could not be focused.", flush=True)
        update_hud_retrying("CLI Not Accessible")
        time.sleep(1.0)
        close_hud()
        return False

    # Wait for window manager focus to fully settle on terminal
    time.sleep(0.08)

    saved_vol = adapter.get_master_volume()
    if saved_vol is None:
        saved_vol = DEFAULT_NORMAL_VOLUME

    # Dynamic music detection & ducking to 15%
    playing_music = adapter.get_playing_music_players()
    paused_music = []
    if playing_music:
        print(f"[Voice Trigger] Active music detected on {playing_music}. Pausing music and ducking volume to 15%...", flush=True)
        paused_music = adapter.pause_music_players(playing_music)
        adapter.set_master_volume(15)

    # Smart Paced Multi-Attempt Initiation: 3.2s wait per attempt (> 3.0s)
    is_active = robust_start_recording(max_attempts=3, probe_timeout=3.2, mode_hud_pill="Ctrl+Alt")

    if not is_active:
        _consecutive_initiation_failures += 1
        print(f"[Voice Trigger] ERROR: Recording line DID NOT APPEAR after 3 attempts (Consecutive failures: {_consecutive_initiation_failures}). Aborting.", flush=True)
        update_hud_error("Failed to Start")
        if paused_music:
            adapter.resume_music_players(paused_music)
        if saved_vol is not None and paused_music:
            adapter.set_master_volume(saved_vol)
        play_sound("initiation_failed")
        time.sleep(1.5)
        close_hud()
        clear_state()
        if _consecutive_initiation_failures >= 3:
            show_initiation_failure_alert("CLI Dictation")
            _consecutive_initiation_failures = 0
        return False

    # Successful initiation: reset failure streak & record rolling telemetry
    _consecutive_initiation_failures = 0
    try:
        init_duration = time.time() - _turn_start_time
        new_avg = prompt_history.record_initiation_time(init_duration)
        print(f"[Voice Trigger] Handshake verified in {init_duration:.2f}s (New rolling average: {new_avg:.2f}s).", flush=True)
    except Exception:
        pass

    # Recording verified live! Transition HUD to active speech listening and play cheerful chime
    _recording_start_time = time.time()
    update_hud_live_counts(0, 0)
    play_sound("2_listening_active")

    arm_watchdog(WATCHDOG_TIMEOUT_SECONDS)
    save_state(True, "cli", saved_vol, None, is_realtime=False, paused_players=paused_music)

    # Launch continuous status monitor for CLI dictation as well
    global _recording_monitor_stop_event, _recording_monitor_thread
    _recording_monitor_stop_event.clear()
    _recording_monitor_thread = threading.Thread(
        target=_recording_status_watcher,
        args=(saved_vol, None, False),
        daemon=True
    )
    _recording_monitor_thread.start()

    print("[Voice Trigger] SUCCESS: Direct CLI voice recording active (verified).", flush=True)
    return True

def stop_cli_dictation(saved_volume=None) -> bool:
    global _frozen_turn_duration, _active_speaking_seconds, _speech_start_time, _speech_last_active_time, _turn_start_time
    _freeze_turn_duration()
    print("[Voice Trigger] [STOP] Concluding direct Antigravity CLI dictation...", flush=True)
    disarm_watchdog()
    _recording_monitor_stop_event.set()

    # Event 3: Transcribing Started (Loud Alert Tone) - boost to 90% immediately
    chosen_element = prompt_history.get_next_element_theme()
    update_hud_theme(chosen_element)
    play_sound("3_transcribing_started")

    # 1. Update HUD to Transcribing status (keep HUD open to stream live word counts!)
    update_hud_transcribing("Transcribing speech... Finalizing audio...")

    # 2. Conclude recording in CLI if still active (with double-check retry)
    for stop_attempt in range(1, 3):
        if adapter.is_terminal_recording():
            print(f"[Voice Trigger] CLI microphone recording is active (Attempt {stop_attempt}/2). Sending F5...", flush=True)
            adapter.ensure_cli_focused()
            time.sleep(0.04)
            adapter.send_f5()
            time.sleep(0.30)
            if not adapter.is_terminal_recording():
                break
        else:
            print("[Voice Trigger] CLI recording is stopped/finalizing. Skipping F5.", flush=True)
            time.sleep(0.06)
            break

    # 3. Dynamic Settling Detection with Live Word Count in HUD!
    transcribed_text = ""
    last_text = ""
    stable_count = 0
    empty_prompt_cycles = 0
    poll_interval = 0.05
    required_stable_cycles = 10  # 10 * 0.05s = 0.5s of word count stability after finishing disappears
    start_poll = time.time()
    max_settle_wait = 60.0
    still_finishing_stable_count = 0
    stuck_recording_count = 0

    while time.time() - start_poll < max_settle_wait:
        time.sleep(poll_interval)
        snap = adapter.get_terminal_snapshot()
        current_text = snap["prompt_text"].strip()
        status_text = snap["status_text"].lower()
        is_transcribing = snap["is_transcribing"]
        is_rec = snap["is_recording"]
        is_no_speech_snap = snap["is_no_speech"]

        # Dynamic live word count to HUD!
        if current_text:
            empty_prompt_cycles = 0
            w_count = len(current_text.split())
            c_count = len(current_text)
            update_hud_counts(w_count, c_count)
            update_hud_stream_text(current_text)
            if current_text != last_text:
                last_text = current_text
                stable_count = 0
                still_finishing_stable_count = 0
                stuck_recording_count = 0
                print(f"[Voice Trigger] Generating text in CLI... ({w_count} words, {c_count} chars)", flush=True)

        # Fast 5-second timeout if no speech / text returned from speech engine
        if (time.time() - start_poll >= 5.0) and not current_text and not last_text:
            print("[Voice Trigger] CLI dictation timed out after 5.0s with no speech text returned.", flush=True)
            break

        # Smart Guard: if terminal is still stuck showing active recording line during transcribing phase
        if is_rec:
            stuck_recording_count += 1
            if stuck_recording_count >= 10:  # 1.0s stuck in recording
                print("[Voice Trigger] Terminal still shows recording line during transcribing phase. Sending F5 to force close recording...", flush=True)
                adapter.ensure_cli_focused()
                time.sleep(0.04)
                adapter.send_f5()
                time.sleep(0.20)
                stuck_recording_count = 0
            continue
        else:
            stuck_recording_count = 0

        # Check if CLI already reported 'No speech detected'
        if not current_text and is_no_speech_snap:
            print("[Voice Trigger] Detected 'No speech detected' in Antigravity CLI. Finalizing immediately without waiting.", flush=True)
            break

        # As long as status bar indicates active transcribing, generating, or finishing:
        if is_transcribing:
            stable_count = 0
            empty_prompt_cycles = 0
            update_hud_transcribing("Transcribing speech... Generating complete prompt...")
            if current_text and current_text == last_text:
                still_finishing_stable_count += 1
                if still_finishing_stable_count >= 40 and "insert what you have" in status_text:
                    print("[Voice Trigger] Transcription text static for 4s during 'insert what you have'. Tapping F5 to commit...", flush=True)
                    adapter.ensure_cli_focused()
                    time.sleep(0.04)
                    adapter.send_f5()
                    time.sleep(0.15)
                    still_finishing_stable_count = 0
            continue

        # Transcribing and finishing have ended at bottom status bar!
        # CLI is back to idle prompt. Now verify text amount has stabilized for 0.5s.
        if current_text:
            if current_text == last_text:
                stable_count += 1
                if stable_count >= required_stable_cycles:
                    transcribed_text = current_text
                    print(f"[Voice Trigger] CLI dictation complete & settled: {len(transcribed_text)} chars ({len(transcribed_text.split())} words, stable for {required_stable_cycles * poll_interval:.2f}s).", flush=True)
                    break
            else:
                # Text amount is still changing: reset stable counter to check for another 0.5s
                last_text = current_text
                stable_count = 0
        else:
            if last_text:
                current_text = last_text
            stable_count = 0
            if not is_transcribing and not is_rec:
                empty_prompt_cycles += 1
                if empty_prompt_cycles >= 5:
                    print("[Voice Trigger] Terminal idle and prompt empty (submitted via Enter or completed). Concluding immediately...", flush=True)
                    break

    # 4. Restore audio volume and resume music
    state = get_state()
    paused_music = state.get("paused_players", [])
    if saved_volume is None:
        saved_volume = state.get("saved_volume")
    if saved_volume is not None:
        adapter.set_master_volume(saved_volume)
    if paused_music:
        adapter.resume_music_players(paused_music)

    # 5. Save prompt & Show Achievement
    if transcribed_text:
        w_cnt = len(transcribed_text.split())
        turn_wpm = calculate_turn_wpm(w_cnt)

        delta_wpm, avg_wpm = _persist_turn(transcribed_text, turn_wpm, w_cnt, "CLI Voice")
        live_cfg = load_config()
        if bool(live_cfg.get("enable_wpm_achievement", ENABLE_WPM_ACHIEVEMENT)):
            anim_idx = get_next_anim_idx()
            update_hud_pasted(2, wpm=turn_wpm, delta=delta_wpm, avg_wpm=avg_wpm, word_count=w_cnt, anim_idx=anim_idx)
            time.sleep(float(live_cfg.get("achievement_duration_seconds", ACHIEVEMENT_DURATION_SECONDS)))

        close_hud()
        clear_state()
        # Event 4: Concluded
        play_sound("4_pasted_done")
        print("[Voice Trigger] SUCCESS: Concluded CLI dictation with live word count.", flush=True)
        return True
    else:
        error_msg = "No Speech Detected"
        print(f"[Voice Trigger] {error_msg} (timed out after 5s).", flush=True)
        update_hud_error(error_msg)
        play_sound("initiation_failed")

        global _error_dismiss_stop_event, _error_dismiss_thread
        _error_dismiss_stop_event.clear()

        def _dismiss_error_hud_cli():
            for _ in range(25):
                if _error_dismiss_stop_event.is_set():
                    return
                time.sleep(0.1)
            if not _error_dismiss_stop_event.is_set():
                close_hud()

        _error_dismiss_thread = threading.Thread(target=_dismiss_error_hud_cli, daemon=True)
        _error_dismiss_thread.start()

        clear_state()
        return False

def finalize_cli_on_enter(saved_volume=None):
    """
    Called when user presses Enter directly during Right-Alt CLI dictation.
    Antigravity CLI immediately accepts the text and starts working.
    This restores audio volume, disarms the watchdog, and dismisses the HUD instantly.
    """
    global _frozen_turn_duration, _active_speaking_seconds, _speech_start_time, _speech_last_active_time, _turn_start_time
    _freeze_turn_duration()
    if not execution_lock.acquire(timeout=2.0):
        return
    try:
        state = get_state()
        if not state.get("is_dictating") or state.get("mode") != "cli":
            return

        print("[Voice Trigger] User submitted via Enter key -> Antigravity execution started.", flush=True)
        disarm_watchdog()
        _recording_monitor_stop_event.set()
        if _recording_monitor_thread and _recording_monitor_thread.is_alive() and threading.current_thread() is not _recording_monitor_thread:
            _recording_monitor_thread.join(timeout=0.5)

        prompt_txt = adapter.get_terminal_prompt_text().strip()
        if prompt_txt and SAVE_RECENT_PROMPTS:
            w_cnt = len(prompt_txt.split())
            turn_wpm = calculate_turn_wpm(w_cnt)
            try:
                prompt_history.save_prompt(prompt_txt, wpm=turn_wpm, word_count=w_cnt)
            except Exception as e:
                print(f"[Voice Trigger] Error saving prompt history: {e}", flush=True)

            try:
                prompt_history.record_telemetry(turn_wpm, w_cnt)
            except Exception as e:
                print(f"[Voice Trigger] Error recording telemetry: {e}", flush=True)

        saved_vol = saved_volume if saved_volume is not None else state.get("saved_volume")
        paused_music = state.get("paused_players", [])
        if saved_vol is not None:
            adapter.set_master_volume(saved_vol)
        if paused_music:
            adapter.resume_music_players(paused_music)

        close_hud()
        clear_state()
        play_sound("4_pasted_done")
        print("[Voice Trigger] SUCCESS: CLI dictation finalized immediately on Enter.", flush=True)
    finally:
        try:
            execution_lock.release()
        except RuntimeError:
            pass

def _force_clear_cli_prompt(stop_recording_first: bool = False) -> None:
    """Stops active recording (if any) and clears Antigravity CLI prompt buffer.
    In agy CLI, single Escape stops recording or arms clear; double Escape wipes
    even multi-line wrapped text cleanly. Verifies the prompt snapshot is empty."""
    try:
        if stop_recording_first or adapter.is_terminal_recording():
            adapter.send_escape()
            time.sleep(0.08)

        for _ in range(3):
            snap = adapter.get_terminal_snapshot()
            has_text = bool((snap.get("prompt_text") or "").strip())
            still_rec = bool(snap.get("is_recording"))
            if not has_text and not still_rec:
                return
            adapter.send_escape()
            time.sleep(0.08)
            adapter.send_escape()
            time.sleep(0.08)

        snap = adapter.get_terminal_snapshot()
        if (snap.get("prompt_text") or "").strip():
            suppress_synthetic(0.45)
            adapter.clear_terminal_prompt()
            time.sleep(0.04)
    except Exception as e:
        print(f"[Voice Trigger] Prompt clear warning: {e}", flush=True)


def abort_cli_dictation():
    """Called when user presses Escape during active dictation (any mode).
    Silently saves any captured text into recent_prompts.txt, NEVER pastes,
    shows NO error screen, and dissolves the HUD smoothly."""
    if not execution_lock.acquire(timeout=2.0):
        return
    try:
        state = get_state()
        if not state.get("is_dictating"):
            return

        print("[Voice Trigger] User pressed Escape -> Silent save to history + shatter close (no paste).", flush=True)
        disarm_watchdog()
        _recording_monitor_stop_event.set()
        if _recording_monitor_thread and _recording_monitor_thread.is_alive() and threading.current_thread() is not _recording_monitor_thread:
            _recording_monitor_thread.join(timeout=0.5)

        # Grab any text already dictated, stop recording, and clear CLI buffer via double-Escape
        captured_text = ""
        try:
            snap = adapter.get_terminal_snapshot()
            captured_text = (snap.get("prompt_text") or "").strip()
            _force_clear_cli_prompt(stop_recording_first=True)
        except Exception as e:
            print(f"[Voice Trigger] Escape cleanup warning: {e}", flush=True)

        # Silently archive text into recent_prompts.txt without pasting
        if captured_text:
            try:
                wc = len(captured_text.split())
                prompt_history.save_prompt(captured_text, wpm=calculate_turn_wpm(wc), word_count=wc)
                print(f"[Voice Trigger] Silently saved {wc} words to recent prompts history.", flush=True)
            except Exception as e:
                print(f"[Voice Trigger] Error saving escaped prompt: {e}", flush=True)

        saved_vol = state.get("saved_volume")
        paused_music = state.get("paused_players", [])
        if saved_vol is not None:
            adapter.set_master_volume(saved_vol)
        if paused_music:
            adapter.resume_music_players(paused_music)

        clear_state()
        play_sound("initiation_failed")
        close_hud(shatter=True)
    finally:
        try:
            execution_lock.release()
        except RuntimeError:
            pass

# -------------------------------------------------------------
# Mode 2: Universal Dictation Bridge (Right Ctrl + Right Alt)
# -------------------------------------------------------------
def start_universal_dictation(force_realtime: Optional[bool] = None, is_note_mode: bool = False) -> bool:
    global _is_initiating
    _is_initiating = True
    try:
        return _start_universal_dictation_inner(force_realtime=force_realtime, is_note_mode=is_note_mode)
    finally:
        _is_initiating = False

def _start_universal_dictation_inner(force_realtime: Optional[bool] = None, is_note_mode: bool = False) -> bool:
    global _consecutive_initiation_failures, _turn_start_time, _speech_start_time, _speech_last_active_time, _active_speaking_seconds, _last_poll_time, _frozen_turn_duration, _recording_start_time
    global _realtime_typed_text, _realtime_typing_success, _is_realtime_active
    global _close_live_stop_event, _clipboard_restore_stop_event, _error_dismiss_stop_event
    _close_live_stop_event.set()
    _clipboard_restore_stop_event.set()
    _error_dismiss_stop_event.set()
    cancel_clipboard_countdown()
    _turn_start_time = time.time()
    _recording_start_time = 0.0
    _speech_start_time = None
    _speech_last_active_time = None
    _active_speaking_seconds = 0.0
    _last_poll_time = 0.0
    _frozen_turn_duration = None
    _realtime_typed_text = ""
    _realtime_typing_success = False
    cfg = load_config()
    if is_note_mode:
        _is_realtime_active = False
    elif force_realtime is not None:
        _is_realtime_active = bool(force_realtime)
    else:
        _is_realtime_active = bool(cfg.get("enable_realtime_typing", False))

    print(f"[Universal Voice] [START] Initiating Universal Voice Bridge (realtime_typing={_is_realtime_active}, is_note_mode={is_note_mode})...", flush=True)
    origin_window = adapter.get_active_window_id()
    if not adapter.find_cli_window():
        # Auto-start embedded VTE host on cold/crashed start before falling back to missing-CLI dialog
        if not adapter.ensure_cli_focused():
            print("[Universal Voice] Antigravity CLI window not found for STT.", flush=True)
            handle_missing_cli()
            return False

    if not origin_window:
        origin_window = adapter.get_active_window_id()
    print(f"[Universal Voice] Active origin window: {hex(origin_window) if origin_window else 'None'}", flush=True)

    # 1. Instant HUD feedback
    init_start_time = time.time()
    avg_init = prompt_history.get_average_initiation_time()
    if is_note_mode:
        mode_label = "Note Mode"
        show_hud("Ctrl+Alt+N to Finish")
    else:
        mode_label = "Ctrl+Alt" if _is_realtime_active else "Alt"
        show_hud(f"{mode_label} to Finish")
    update_hud_connecting("Connecting to voice engine...", expected_duration=avg_init)
    update_hud_realtime(_is_realtime_active)
    if is_note_mode:
        update_hud_note_mode(True)

    # Brief settle only when switching workspaces to external CLI window
    if not adapter.is_embedded_cli_active():
        time.sleep(0.03)

    # 2. Focus CLI terminal ONCE
    if not adapter.ensure_cli_focused():
        print("[Universal Voice] Antigravity CLI window could not be focused.", flush=True)
        update_hud_retrying("CLI Not Accessible")
        time.sleep(0.8)
        close_hud()
        return False

    time.sleep(0.03)
    # Cancel any hanging recording session and wipe leftover CLI prompt via double-Escape
    _force_clear_cli_prompt(stop_recording_first=False)

    saved_vol = adapter.get_master_volume()
    if saved_vol is None:
        saved_vol = DEFAULT_NORMAL_VOLUME

    # Dynamic music detection & ducking honoring DUCK_AUDIO / DUCKED_VOLUME_PERCENT
    paused_music = []
    if DUCK_AUDIO:
        playing_music = adapter.get_playing_music_players()
        if playing_music:
            print(f"[Universal Voice] Active music detected on {playing_music}. Pausing music and ducking volume to {DUCKED_VOLUME_PERCENT}%...", flush=True)
            paused_music = adapter.pause_music_players(playing_music)
            adapter.set_master_volume(DUCKED_VOLUME_PERCENT)

    # 3. Fast status-driven initiation
    is_active = robust_start_recording(max_attempts=2, probe_timeout=2.0, mode_hud_pill=mode_label)

    if not is_active:
        _consecutive_initiation_failures += 1
        print(f"[Universal Voice] ERROR: Recording line DID NOT APPEAR after 2 attempts (Consecutive failures: {_consecutive_initiation_failures}). Aborting.", flush=True)
        # CRITICAL: Always return focus to origin_window UNDER THE SHROUD first so CLI is never exposed!
        if origin_window:
            adapter.focus_window_id(origin_window)
            time.sleep(0.06)
        update_hud_dimmer_active(False)
        update_hud_error("Failed to Start")
        if paused_music:
            adapter.resume_music_players(paused_music)
        if saved_vol is not None and paused_music:
            adapter.set_master_volume(saved_vol)
        play_sound("initiation_failed")
        time.sleep(1.2)
        close_hud()
        clear_state()
        if _consecutive_initiation_failures >= 3:
            show_initiation_failure_alert("Universal Dictation")
            _consecutive_initiation_failures = 0
        return False

    _consecutive_initiation_failures = 0

    if origin_window:
        time.sleep(0.04)
        adapter.focus_window_id(origin_window)
        time.sleep(0.04)

    # 4. Successful initiation: record rolling telemetry and display temporary top-pill stats
    try:
        init_dur = time.time() - init_start_time
        new_avg = prompt_history.record_initiation_time(init_dur)
        _send_hud_cmd(f"init_stats:{init_dur:.3f}:{new_avg:.3f}")
        print(f"[Universal Voice] Complete scenario initiation verified in {init_dur:.2f}s (New rolling average: {new_avg:.2f}s).", flush=True)
    except Exception:
        pass

    # Transition HUD to active speech listening & play cheerful chime
    _recording_start_time = time.time()
    update_hud_live_counts(0, 0)
    play_sound("2_listening_active")

    arm_watchdog(WATCHDOG_TIMEOUT_SECONDS)
    save_state(True, "universal", saved_vol, origin_window, is_realtime=_is_realtime_active, is_note_mode=is_note_mode, paused_players=paused_music)

    # 5. Launch continuous status monitor to detect if CLI times out or auto-finalizes
    global _recording_monitor_stop_event, _recording_monitor_thread
    _recording_monitor_stop_event.clear()
    _recording_monitor_thread = threading.Thread(
        target=_recording_status_watcher,
        args=(saved_vol, origin_window, _is_realtime_active),
        daemon=True
    )
    _recording_monitor_thread.start()

    print("[Universal Voice] SUCCESS: Universal voice listening verified active, bottom HUD displayed.", flush=True)
    return True

def stop_universal_dictation(saved_volume=None, origin_window=None) -> bool:
    global _frozen_turn_duration, _active_speaking_seconds, _speech_start_time, _speech_last_active_time, _turn_start_time
    global _realtime_typed_text, _realtime_typing_success, _is_realtime_active, _is_finalizing_bridge
    _is_finalizing_bridge = True
    try:
        s = get_state()
        paused_music = s.get("paused_players", [])
        if saved_volume is None:
            saved_volume = s.get("saved_volume")
        if s.get("is_realtime") is not None:
            _is_realtime_active = bool(s.get("is_realtime"))
        _freeze_turn_duration()
        print("[Universal Voice] [STOP] Finalizing Universal Voice Bridge...", flush=True)
        disarm_watchdog()
        _recording_monitor_stop_event.set()
        if _recording_monitor_thread and _recording_monitor_thread.is_alive() and threading.current_thread() is not _recording_monitor_thread:
            _recording_monitor_thread.join(timeout=0.5)

        # =========================================================================
        # REAL-TIME STREAMING DICTATION CONCLUSION (Live Typing Discard & Return)
        # =========================================================================
        if _is_realtime_active:
            print("[Universal Voice] Concluding live typing: switching to CLI, sending Escape to abort recording, and returning to target...", flush=True)
            disarm_watchdog()
            _recording_monitor_stop_event.set()

            # 1. Show transient transcribing/finishing status in HUD during switch
            update_hud_transcribing("Wrapping up live typing...")
            update_hud_progress(0.85, "Wrapping up...")

            # 2. Check for any final settling tail and enqueue it
            global _live_typer
            try:
                curr_term_text = adapter.get_terminal_prompt_text().strip()
                if curr_term_text:
                    missing_tail = compute_missing_tail(_realtime_typed_text, curr_term_text)
                    if missing_tail and _live_typer:
                        _live_typer.enqueue_delta(0, missing_tail)
                        _realtime_typed_text = curr_term_text
            except Exception as e:
                print(f"[RealTime Stop] Error checking final tail: {e}", flush=True)

            # 3. Flush remaining letter-by-letter queue
            if _live_typer:
                _live_typer.flush_and_stop()

            # 4. Under-the-hood CLI cleanup: Focus CLI and send double-Escape to abort recording & clear buffer!
            try:
                adapter.ensure_cli_focused()
                time.sleep(0.04)
                _force_clear_cli_prompt(stop_recording_first=True)
            except Exception as e:
                print(f"[RealTime Stop] Error sending Escape to CLI: {e}", flush=True)
            finally:
                subprocess.run(["pkill", "-INT", "-x", "pw-record|arecord"], check=False)

            # 5. Return focus to origin window immediately!
            if origin_window:
                adapter.focus_window_id(origin_window)
                time.sleep(0.04)

            # 6. Restore audio volume and resume music
            if saved_volume is not None:
                adapter.set_master_volume(saved_volume)
            if paused_music:
                adapter.resume_music_players(paused_music)

            # CRITICAL: Live typing session has finished! Mark state as idle immediately!
            clear_state()

            final_text = _realtime_typed_text
            if final_text:
                word_count = len(final_text.split())
                turn_wpm = calculate_turn_wpm(word_count)
                delta_wpm, avg_wpm = _persist_turn(final_text, turn_wpm, word_count, "RealTime Stop")
                play_sound("4_pasted_done")
                update_hud_typed(3, wpm=turn_wpm, delta=delta_wpm, avg_wpm=avg_wpm, word_count=word_count)

                global _close_live_stop_event
                _close_live_stop_event.clear()

                def _close_live():
                    if _close_live_stop_event.wait(2.5):
                        return
                    close_hud()
                threading.Thread(target=_close_live, daemon=True).start()
                return True
            else:
                _close_live_stop_event.clear()
                update_hud_error("No Speech Detected")
                play_sound("initiation_failed")
                def _close_live_err():
                    if _close_live_stop_event.wait(1.5):
                        return
                    close_hud()
                threading.Thread(target=_close_live_err, daemon=True).start()
                return False

        # =========================================================================
        # NORMAL DICTATION PATH: Fast Status-Driven Closing (Live-Testing Model)
        # =========================================================================
        # 1. Snap screen pitch black only when switching workspaces to external CLI window
        is_embedded_stop = adapter.is_embedded_cli_active()
        if not is_embedded_stop:
            update_hud_dimmer_active(True)
            time.sleep(0.03)

        # 2. Update HUD to transcribing state immediately
        chosen_element = prompt_history.get_next_element_theme()
        update_hud_theme(chosen_element)
        play_sound("3_transcribing_started")
        update_hud_transcribing("Transcribing...")
        update_hud_progress(0.20, "Transcribing...")

        # 3. Conclude recording in CLI under-the-hood (UNDER DARK SHROUD): Send F5 and verify via AT-SPI
        recording_stopped = False
        if adapter.is_terminal_recording():
            for stop_attempt in range(1, 6):
                print(f"[Universal Voice] Concluding recording (Attempt {stop_attempt}/5). Sending F5...", flush=True)
                adapter.ensure_cli_focused()
                time.sleep(0.03)
                suppress_synthetic(0.25)
                adapter.send_f5()
                # Fast status probe every 25ms up to 0.8s
                for _ in range(32):
                    time.sleep(0.025)
                    if not adapter.is_terminal_recording():
                        recording_stopped = True
                        break
                if recording_stopped:
                    break

            if not recording_stopped and adapter.is_terminal_recording():
                print("[Universal Voice] ERROR: Recording still stuck after 5 attempts! Aborting.", flush=True)
                if origin_window:
                    adapter.focus_window_id(origin_window)
                    time.sleep(0.04)
                update_hud_dimmer_active(False)
                time.sleep(0.02)
                close_hud()
                clear_state()
                play_sound("initiation_failed")
                return False
        else:
            print("[Universal Voice] Microphone recording is stopped/finalizing in CLI. Skipping F5.", flush=True)

        update_hud_progress(0.28, "Transcribing...")

        # 4. Status-Driven & Static-Text Settling Detection (User's 1.5s architecture)
        transcribed_text = ""
        last_text = ""
        prev_idle_text = ""
        idle_empty_since: Optional[float] = None
        static_cycles = 0  # Counts consecutive cycles of identical text
        poll_interval = 0.035  # 35ms fast checking frequency (warm AT-SPI is ~0.5ms)
        start_poll = time.time()
        max_settle_wait = 25.0  # Generous window for long multi-minute speech turns
        max_no_text_timeout = 5.0  # Hard timeout: if no text appears within 5.0s, fail fast and return to main screen

        while time.time() - start_poll < max_settle_wait:
            time.sleep(poll_interval)
            snap = adapter.get_terminal_snapshot()
            current_text = snap["prompt_text"].strip()
            is_transcribing = snap["is_transcribing"]
            is_rec = snap["is_recording"]
            is_no_speech = snap["is_no_speech"]

            # Dynamic feedback on word stream growth
            if current_text:
                idle_empty_since = None
                w_count = len(current_text.split())
                c_count = len(current_text)
                update_hud_counts(w_count, c_count)

                # Real-time progress update (0.35 -> 0.70)
                prog = min(0.68, 0.35 + (w_count * 0.015))
                update_hud_progress(prog, "Transcribing...")

                if not _is_realtime_active:
                    update_hud_stream_text(current_text)
                elif origin_window:
                    # Direct real-time typing of settling delta into origin window without backspacing
                    try:
                        delta = compute_missing_tail(_realtime_typed_text, current_text)
                        if delta:
                            adapter.type_text(delta, win_id=origin_window)
                            _realtime_typed_text = current_text
                            _realtime_typing_success = True
                    except Exception as e:
                        print(f"[Universal Voice] Settling live typing error: {e}", flush=True)

                if current_text != last_text:
                    # New words arrived from speech engine: reset static counter
                    last_text = current_text
                    static_cycles = 0
                    print(f"[Universal Voice] Generating text... ({w_count} words, {c_count} chars)", flush=True)
                else:
                    # Text remained identical for this cycle
                    static_cycles += 1

            # Fast 5-second timeout if voice engine has not returned any text
            if (time.time() - start_poll >= max_no_text_timeout) and not current_text and not last_text:
                print(f"[Universal Voice] Transcription timed out after {max_no_text_timeout:.1f}s with no speech text returned.", flush=True)
                break

            # Fast-path: ignore unreadable AT-SPI frames; abort immediately on explicit 'No speech detected',
            # or after >= 0.9s of confirmed readable idle with empty prompt (prevents 70ms false aborts!)
            if not current_text and not last_text:
                if not snap["readable"]:
                    idle_empty_since = None
                    continue
                if is_no_speech:
                    print("[Universal Voice] Detected 'No speech detected' in Antigravity CLI. Finalizing immediately without waiting.", flush=True)
                    break
                if not is_transcribing and not is_rec:
                    if idle_empty_since is None:
                        idle_empty_since = time.time()
                    elif time.time() - idle_empty_since >= 0.9:
                        print("[Universal Voice] Terminal confirmed idle with empty prompt (>=0.9s). Concluding no speech.", flush=True)
                        break
                else:
                    idle_empty_since = None
            else:
                idle_empty_since = None

            # As long as status bar indicates active transcribing, generating, or finishing:
            if is_transcribing:
                update_hud_transcribing("Transcribing...")
                continue

            # FAST-PATH 1: Transcribing/recording ended at bottom status bar; confirm identical text across 2 consecutive 35ms polls (no extra sleep!)
            if current_text and not is_transcribing and not is_rec:
                if current_text == prev_idle_text:
                    transcribed_text = current_text
                    print(f"[Universal Voice] Status bar finalized & text confirmed: {len(transcribed_text)} chars ({len(transcribed_text.split())} words).", flush=True)
                    break
                prev_idle_text = current_text
            else:
                prev_idle_text = ""

            # SAFETY GUARD 2 (User's 1.5s static-text architecture):
            # If text has remained completely static for 1.5s without any changes:
            if current_text and static_cycles >= int(1.5 / poll_interval):
                transcribed_text = current_text
                print(f"[Universal Voice] Text static for 1.5s without changes. Finalizing complete prompt ({len(transcribed_text)} chars).", flush=True)
                break
            else:
                if last_text:
                    current_text = last_text

        if not transcribed_text and last_text:
            transcribed_text = last_text

        print(f"[Universal Voice] Extracted full text ({len(transcribed_text)} chars): {repr(transcribed_text)}", flush=True)

        # Final real-time tail check: append any missing text into origin_window (NO BACKSPACE)
        if _is_realtime_active and origin_window and transcribed_text:
            try:
                missing_tail = compute_missing_tail(_realtime_typed_text, transcribed_text)
                if missing_tail:
                    print(f"[Universal Voice] Appending missing settled tail in origin window: {repr(missing_tail)}", flush=True)
                    adapter.type_text(missing_tail, win_id=origin_window)
                    _realtime_typed_text = transcribed_text
                _realtime_typing_success = True
            except Exception as e:
                print(f"[Universal Voice] Error finalizing real-time delta: {e}", flush=True)

        update_hud_progress(0.88, "Finalizing...")

        # 5. Backup previous clipboard content (text or binary/image) & copy full text to clipboard
        prev_clipboard = None
        if transcribed_text:
            try:
                prev_clipboard = adapter.snapshot_clipboard()
            except Exception:
                prev_clipboard = None
            adapter.copy_to_clipboard(transcribed_text)
            time.sleep(0.04)

        # Clear CLI prompt buffer UNDER THE SHROUD before leaving CLI (always verify CLI focus, fail-closed)
        try:
            suppress_synthetic(0.45)
            adapter.clear_terminal_prompt()
        except Exception as e:
            print(f"[Universal Voice] Error clearing CLI prompt: {e}", flush=True)

        update_hud_progress(0.95, "Pasting...")

        # 6. Focus origin window only if needed (embedded mode never left it!)
        origin_focused = True
        if origin_window and adapter.get_active_window_id() != origin_window:
            origin_focused = adapter.focus_window_id(origin_window)
            time.sleep(0.01)

        # 7. Drop the black screen shroud if it was enabled
        if not is_embedded_stop:
            update_hud_dimmer_active(False)
            time.sleep(0.01)

        is_note_mode = bool(s.get("is_note_mode", False))

        if transcribed_text:
            word_count = len(transcribed_text.split())
            turn_wpm = calculate_turn_wpm(word_count)

            if is_note_mode:
                append_to_direct_notes(transcribed_text, word_count)
                # Note saved: restore remembered volume directly and resume music
                if saved_volume is not None:
                    adapter.set_master_volume(saved_volume)
                if paused_music:
                    adapter.resume_music_players(paused_music)
                clear_state()
                print(f"[Universal Voice] Saved direct voice note to {DIRECT_NOTES_FILE} ({word_count} words).", flush=True)
                update_hud_progress(1.00, "Note Saved!")

                delta_wpm, avg_wpm = _persist_turn(transcribed_text, turn_wpm, word_count, "Universal Voice")
                play_sound("4_pasted_done")
                update_hud_pasted(2, wpm=turn_wpm, delta=delta_wpm, avg_wpm=avg_wpm, word_count=word_count, is_note=True)

                global _close_note_stop_event
                _close_note_stop_event.clear()

                def _close_note():
                    if not _close_note_stop_event.wait(timeout=2.0):
                        close_hud()
                threading.Thread(target=_close_note, daemon=True).start()
                return True
            else:
                if origin_focused:
                    suppress_synthetic(0.45)
                    adapter.paste_bullet_transcription(origin_window, already_focused=True)
                else:
                    print(f"[Universal Voice] WARNING: Could not verify focus on {hex(origin_window) if origin_window else None}; text kept on clipboard.", flush=True)
                # Paste completed: restore remembered volume directly and resume music
                if saved_volume is not None:
                    adapter.set_master_volume(saved_volume)
                if paused_music:
                    adapter.resume_music_players(paused_music)
                clear_state()
                print("[Universal Voice] Pasted bullet transcription (> text) into target window.", flush=True)

                update_hud_progress(1.00, "Complete!")

                delta_wpm, avg_wpm = _persist_turn(transcribed_text, turn_wpm, word_count, "Universal Voice")

                global _clipboard_restore_stop_event, _clipboard_restore_thread, _saved_previous_clipboard, _saved_dictated_clipboard_text
                _saved_previous_clipboard = prev_clipboard
                _saved_dictated_clipboard_text = transcribed_text
                _clipboard_restore_stop_event.clear()
                anim_idx = get_next_anim_idx()

                live_cfg = load_config()
                show_wpm = bool(live_cfg.get("enable_wpm_achievement", True))
                countdown_secs = max(1, min(30, int(live_cfg.get("safety_countdown_seconds", 10))))

                def _restore_clipboard(wpm_val, delta_val, avg_val, wc_val, anim):
                    for sec in range(countdown_secs, 0, -1):
                        if _clipboard_restore_stop_event.is_set():
                            return
                        update_hud_pasted(
                            sec,
                            wpm=wpm_val if show_wpm else 0,
                            delta=delta_val if show_wpm else 0,
                            avg_wpm=avg_val if show_wpm else 0,
                            word_count=wc_val,
                            anim_idx=anim,
                        )
                        time.sleep(1.0)

                    if _clipboard_restore_stop_event.is_set():
                        return

                    _restore_saved_clipboard(reason=f"{countdown_secs}s timer")
                    close_hud()

                _clipboard_restore_thread = threading.Thread(
                    target=_restore_clipboard,
                    args=(turn_wpm, delta_wpm, avg_wpm, word_count, anim_idx),
                    daemon=True
                )
                _clipboard_restore_thread.start()

                play_sound("4_pasted_done")
                print("[Universal Voice] SUCCESS: Concluded Universal Voice Bridge.", flush=True)
                return True
        else:
            if origin_window:
                adapter.focus_window_id(origin_window)
                time.sleep(0.05)

            # Drop dimmer immediately before presenting error
            update_hud_dimmer_active(False)
            time.sleep(0.02)

            if saved_volume is not None:
                adapter.set_master_volume(saved_volume)
            if paused_music:
                adapter.resume_music_players(paused_music)

            error_msg = "No Speech Detected"
            print(f"[Universal Voice] {error_msg} (timed out after 5s). Returned to origin window.", flush=True)
            update_hud_error(error_msg)
            play_sound("initiation_failed")

            # Schedule auto-dismiss of error HUD after 2.5s if not re-triggered by user
            global _error_dismiss_stop_event, _error_dismiss_thread
            _error_dismiss_stop_event.clear()

            def _dismiss_error_hud_univ():
                for _ in range(25):
                    if _error_dismiss_stop_event.is_set():
                        return
                    time.sleep(0.1)
                if not _error_dismiss_stop_event.is_set():
                    close_hud()

            _error_dismiss_thread = threading.Thread(target=_dismiss_error_hud_univ, daemon=True)
            _error_dismiss_thread.start()

            clear_state(restore_audio=False)
            return False
    finally:
        clear_state()
        _is_finalizing_bridge = False

# -------------------------------------------------------------
# Single-Source-of-Truth Dispatchers
# -------------------------------------------------------------
def trigger_cli_toggle():
    if _is_finalizing_bridge:
        print("[Trigger] Finalization in progress, skipping duplicate CLI strike.", flush=True)
        return False
    if not execution_lock.acquire(timeout=0.6):
        print("[Trigger] CLI toggle busy, skipping duplicate strike.", flush=True)
        return False
    try:
        state = get_state()
        is_dictating = state.get("is_dictating", False) or adapter.is_recording_active()
        saved_volume = state.get("saved_volume")

        if not is_dictating:
            if _is_initiating or _is_finalizing_bridge:
                return False
            play_sound("1_trigger_registered")
            return start_cli_dictation()
        else:
            if _is_initiating:
                print("[Trigger] Still initiating, ignoring premature CLI stop strike.", flush=True)
                return False
            if _recording_start_time > 0 and (time.time() - _recording_start_time) < 0.8:
                print("[Trigger] Min listen grace active (<0.8s), ignoring premature CLI stop.", flush=True)
                return False
            if state.get("mode") == "universal":
                print("[Daemon] Concluding active Universal dictation safely...", flush=True)
                return stop_universal_dictation(saved_volume, state.get("origin_window"))
            return stop_cli_dictation(saved_volume)
    finally:
        execution_lock.release()

def trigger_universal_toggle(force_realtime: Optional[bool] = None, is_note_mode: bool = False):
    if _is_initiating:
        print("[Trigger] Initiation in progress, skipping duplicate Universal strike.", flush=True)
        return False
    if _is_finalizing_bridge:
        print("[Trigger] Finalization in progress, skipping duplicate Universal strike.", flush=True)
        return False
    if not execution_lock.acquire(blocking=False):
        print("[Trigger] Universal toggle busy, skipping duplicate strike.", flush=True)
        return False
    try:
        state = get_state()
        is_dictating = state.get("is_dictating", False)
        saved_volume = state.get("saved_volume")
        origin_window = state.get("origin_window")

        if not is_dictating:
            play_sound("1_trigger_registered")
            return start_universal_dictation(force_realtime=force_realtime, is_note_mode=is_note_mode)
        else:
            if _recording_start_time > 0 and (time.time() - _recording_start_time) < 0.8:
                print("[Trigger] Min listen grace active (<0.8s), ignoring premature Universal stop.", flush=True)
                return False
            if state.get("mode") == "cli":
                print("[Daemon] Concluding active CLI dictation safely...", flush=True)
                return stop_cli_dictation(saved_volume)
            return stop_universal_dictation(saved_volume, origin_window)
    finally:
        execution_lock.release()

def trigger_universal_realtime_toggle():
    return trigger_universal_toggle(force_realtime=True)

def trigger_note_toggle():
    return trigger_universal_toggle(is_note_mode=True)

def trigger_quick_recall():
    """
    Opens Quick Recall selector for last 5 prompts.
    When a prompt is selected:
    - Captures origin window
    - Pastes the text into the active window
    - Arms 10-second clipboard safety restoration countdown
    """
    origin_window = adapter.get_active_window_id()
    print(f"[Quick Recall] Opening prompt selector (Origin window: {origin_window})...", flush=True)

    try:
        proc = subprocess.Popen(
            [sys.executable, os.path.join(SRC_DIR, "selector.py")],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, _ = proc.communicate(timeout=60)
        chosen_text = stdout.strip() if stdout else ""
    except Exception as e:
        print(f"[Quick Recall] Error running selector: {e}", flush=True)
        return

    if not chosen_text:
        print("[Quick Recall] Selection cancelled or no prompt selected.", flush=True)
        return

    print(f"[Quick Recall] Selected prompt ({len(chosen_text)} chars). Pasting into target window...", flush=True)

    # 1. Backup previous clipboard (text or binary/image)
    prev_clipboard = None
    try:
        prev_clipboard = adapter.snapshot_clipboard()
    except Exception:
        prev_clipboard = None

    adapter.copy_to_clipboard(chosen_text)
    time.sleep(0.04)

    # 2. Focus target window and paste
    adapter.paste_bullet_transcription(origin_window)

    # 3. Audio feedback
    play_sound("4_pasted_done")

    # 4. Show HUD pasted docked on taskbar with configured countdown and restore clipboard
    word_count = len(chosen_text.split())
    show_hud(mode_text="Pasted")
    update_hud_mic(adapter.get_active_microphone_name())

    live_cfg = load_config()
    countdown_secs = max(1, min(30, int(live_cfg.get("safety_countdown_seconds", 10))))

    global _clipboard_restore_stop_event, _clipboard_restore_thread, _saved_previous_clipboard, _saved_dictated_clipboard_text
    _saved_previous_clipboard = prev_clipboard
    _saved_dictated_clipboard_text = chosen_text
    _clipboard_restore_stop_event.clear()
    anim_idx = get_next_anim_idx()

    def _restore_clipboard_recall(wc_val, anim):
        for sec in range(countdown_secs, 0, -1):
            if _clipboard_restore_stop_event.is_set():
                print("[Quick Recall] Clipboard countdown interrupted.", flush=True)
                return
            update_hud_pasted(sec, wpm=0, delta=0, avg_wpm=0, word_count=wc_val, anim_idx=anim)
            time.sleep(1.0)

        if _clipboard_restore_stop_event.is_set():
            return

        _restore_saved_clipboard(reason=f"quick recall {countdown_secs}s timer")
        close_hud()

    _clipboard_restore_thread = threading.Thread(
        target=_restore_clipboard_recall,
        args=(word_count, anim_idx),
        daemon=True
    )
    _clipboard_restore_thread.start()

def trigger_settings_gui():
    """Launches Settings & About dashboard in background."""
    print("[Daemon] Opening Settings & About dashboard...", flush=True)
    try:
        subprocess.Popen([sys.executable, os.path.join(SRC_DIR, "settings_gui.py")])
    except Exception as e:
        print(f"[Daemon] Error launching settings GUI: {e}", flush=True)

def run_daemon():
    """Background keyboard listener for Right Alt, Right Ctrl + R Alt, R Shift + R Alt, and R Shift + R Ctrl."""
    if not acquire_daemon_lock():
        sys.exit(0)

    _cleanup_done = False

    def _daemon_cleanup():
        nonlocal _cleanup_done
        if _cleanup_done:
            return
        _cleanup_done = True
        try:
            close_hud(shatter=False)
        except Exception:
            pass
        try:
            clear_state(restore_audio=False)
        except Exception:
            pass
        try:
            if _lock_socket is not None:
                _lock_socket.close()
        except Exception:
            pass

    atexit.register(_daemon_cleanup)

    def _handle_exit_signal(signum, frame):
        _daemon_cleanup()
        sys.exit(0)

    for _sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(_sig, _handle_exit_signal)
        except Exception:
            pass

    print("[Daemon] Starting Antigravity Voice background keyboard listener...", flush=True)

    # Pre-warm embedded VTE CLI host (or legacy window/AT-SPI cache) in background
    def _prewarm_caches():
        try:
            adapter.prewarm()
        except Exception:
            pass
    threading.Thread(target=_prewarm_caches, daemon=True).start()
    print(f"  -> Platform              : {type(adapter).__name__} ({sys.platform})")
    print("  -> [Right Alt / Alt+Shift]: Universal Voice Dictation (Auto-Shield & Auto-Paste)")
    print("  -> [Control + Alt]       : Universal Real-Time Streaming Dictation (Live Direct Typing)")
    print("  -> [Ctrl + Shift + S]    : Preferences & Prompt Dashboard")
    print("  -> Injection Pipeline    : pynput XTest hardware key simulation")
    print("  -> Sync Guard            : Hardware-verified arecord state (zero desync)")
    print(f"  -> Watchdog              : {int(WATCHDOG_TIMEOUT_SECONDS)}s smart auto-paste timeout", flush=True)

    from pynput import keyboard

    ctrl_down = False
    alt_down = False
    shift_down = False

    ctrl_alt_combo = False
    shift_alt_combo = False
    super_alt_combo = False
    super_down = False
    combo_cancelled = False
    alt_r_pressed_alone = False

    def is_super(key):
        if key in (keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('cmd', 'cmd_l', 'cmd_r', 'super', 'super_l', 'super_r', 'windows'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65515, 65516, 0xffeb, 0xffec, 133, 134):
                return True
        except Exception:
            pass
        return False

    def is_key_s(key):
        """Matches key 's'/'S' for explicit Settings shortcut."""
        if getattr(key, 'char', None) in ('s', 'S', '\x13'):
            return True
        try:
            vk = getattr(key, 'vk', None)
            if vk in (115, 83, 39, 0x73, 0x53):
                return True
            name = getattr(key, 'name', '')
            if name in ('s', 'S'):
                return True
        except Exception:
            pass
        return False

    def is_key_n(key):
        """Matches key 'n'/'N' even when modified by Control (which turns char into ASCII 14 '\x0e')."""
        if getattr(key, 'char', None) in ('n', 'N', '\x0e'):
            return True
        try:
            vk = getattr(key, 'vk', None)
            if vk in (110, 78, 57, 0x6e, 0x4e):
                return True
            name = getattr(key, 'name', '')
            if name in ('n', 'N'):
                return True
        except Exception:
            pass
        return False

    def is_key_m(key):
        """Matches key 'm'/'M' even when modified by Control."""
        if getattr(key, 'char', None) in ('m', 'M', '\r'):
            return True
        try:
            vk = getattr(key, 'vk', None)
            if vk in (109, 77, 0x6d, 0x4d):
                return True
            name = getattr(key, 'name', '')
            if name in ('m', 'M'):
                return True
        except Exception:
            pass
        return False

    last_trigger_time = 0.0

    def is_alt_r(key):
        """Matches specifically Right Alt (for dedicated single-key tap)."""
        if getattr(key, 'char', None) is not None:
            return False
        if key in (keyboard.Key.alt_r, keyboard.Key.alt_gr):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('alt_r', 'alt_gr', 'alt_graph', 'meta_r', 'iso_level3_shift'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65406, 65027, 65514, 0xffea, 0xffec, 0xfe03):
                return True
        except Exception:
            pass
        return False

    def is_any_alt(key):
        """Matches any Alt key (Left or Right Alt) for combinations."""
        if getattr(key, 'char', None) is not None:
            return False
        if is_alt_r(key) or key in (keyboard.Key.alt, keyboard.Key.alt_l):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('alt', 'alt_l', 'alt_r', 'alt_gr', 'meta_l', 'meta_r', 'alt_graph', 'iso_level3_shift'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65513, 65514, 65406, 65027, 0xffe9, 0xffea, 0xfe03):
                return True
        except Exception:
            pass
        return False

    def is_ctrl_r(key):
        """Matches specifically Right Control."""
        if getattr(key, 'char', None) is not None:
            return False
        if key in (keyboard.Key.ctrl_r,):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('ctrl_r', 'control_r', 'ctrl_right'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65508, 0xffe4, 105):  # X11 Control_R
                return True
        except Exception:
            pass
        return False

    def is_any_ctrl(key):
        """Matches any Control key (Left or Right Control) for combinations."""
        if getattr(key, 'char', None) is not None:
            return False
        if key in (keyboard.Key.ctrl, keyboard.Key.ctrl_r, keyboard.Key.ctrl_l):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('ctrl', 'ctrl_r', 'ctrl_l', 'control_r', 'control_l', 'control'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65508, 65507, 0xffe4, 0xffe3, 37, 105):
                return True
        except Exception:
            pass
        return False

    def is_any_shift(key):
        """Matches any Shift key (Left or Right Shift) for combinations."""
        if getattr(key, 'char', None) is not None:
            return False
        if key in (keyboard.Key.shift, keyboard.Key.shift_r, keyboard.Key.shift_l):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('shift', 'shift_r', 'shift_right', 'shift_l', 'shift_left'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65506, 65505, 0xffe2, 0xffe1, 50, 62):
                return True
        except Exception:
            pass
        return False

    def is_enter(key):
        if key in (keyboard.Key.enter,):
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('enter', 'return', 'kp_enter'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65293, 65421):  # X11 Return and KP_Enter
                return True
        except Exception:
            pass
        return False

    def is_escape(key):
        if key == keyboard.Key.esc:
            return True
        try:
            name = getattr(key, 'name', '')
            if name in ('esc', 'escape'):
                return True
            vk = getattr(key, 'vk', None)
            if vk in (65307,):  # X11 Escape
                return True
        except Exception:
            pass
        return False

    def on_press(key):
        nonlocal ctrl_down, alt_down, shift_down, super_down
        nonlocal ctrl_alt_combo, shift_alt_combo, super_alt_combo, combo_cancelled
        nonlocal alt_r_pressed_alone

        # Ignore synthetic XTest modifier press events emitted by our own chords
        if time.time() < _suppress_synthetic_until and (is_any_alt(key) or is_any_ctrl(key) or is_any_shift(key)):
            return

        if is_super(key):
            super_down = True
        elif is_any_ctrl(key):
            ctrl_down = True
        elif is_any_alt(key):
            alt_down = True
            if is_alt_r(key):
                alt_r_pressed_alone = True
        elif is_any_shift(key):
            shift_down = True
        elif is_key_s(key):
            if ctrl_down and shift_down:
                combo_cancelled = True
                print("[Daemon] Ctrl + Shift + S detected -> Opening Settings & Dashboard...", flush=True)
                threading.Thread(target=trigger_settings_gui, daemon=True).start()
                return
        elif is_enter(key):
            global _is_finalizing_bridge
            if _is_finalizing_bridge:
                print("[Daemon] [SHIELD] Enter keypress safely intercepted during universal voice finalization to protect CLI buffer.", flush=True)
                return
            state = get_state()
            if state.get("is_dictating") and state.get("mode") == "cli":
                print("[Daemon] Enter key pressed during CLI dictation -> Antigravity execution already started. Finalizing...", flush=True)
                threading.Thread(target=finalize_cli_on_enter, daemon=True).start()
        elif is_key_n(key):
            if ctrl_down and alt_down:
                combo_cancelled = True
                print("[Daemon] Ctrl + Alt + N detected -> Toggling Direct Obsidian Note Capture...", flush=True)
                threading.Thread(target=trigger_note_toggle, daemon=True).start()
                return
        elif is_key_m(key):
            if ctrl_down and alt_down:
                combo_cancelled = True
                print("[Daemon] Ctrl + Alt + M detected -> Toggling Microphone Mute...", flush=True)
                threading.Thread(target=toggle_mic_mute_from_daemon, daemon=True).start()
                return
        elif is_escape(key):
            state = get_state()
            if state.get("is_dictating"):
                print("[Daemon] Escape key pressed during active dictation -> Silent save & shatter close...", flush=True)
                threading.Thread(target=abort_cli_dictation, daemon=True).start()
        else:
            state = get_state()
            is_dictating = state.get("is_dictating", False)
            if not is_dictating:
                if ctrl_down or alt_down or shift_down or super_down:
                    combo_cancelled = True
                if alt_down:
                    alt_r_pressed_alone = False

        # Track active combinations independently
        if ctrl_down and alt_down:
            ctrl_alt_combo = True
        if shift_down and alt_down:
            shift_alt_combo = True
        if super_down and alt_down:
            super_alt_combo = True

    def on_release(key):
        nonlocal ctrl_down, alt_down, shift_down, super_down
        nonlocal ctrl_alt_combo, shift_alt_combo, super_alt_combo, combo_cancelled
        nonlocal alt_r_pressed_alone, last_trigger_time

        try:
            now = time.time()
            # Ignore synthetic xdotool modifier keyup/keydown events while suppressed
            if now < _suppress_synthetic_until and (is_any_alt(key) or is_any_ctrl(key) or is_any_shift(key)):
                if is_any_alt(key):
                    alt_down = False
                if is_any_ctrl(key):
                    ctrl_down = False
                if is_any_shift(key):
                    shift_down = False
                return
            if _is_initiating or _is_finalizing_bridge:
                if is_any_alt(key):
                    alt_down = False
                if is_any_ctrl(key):
                    ctrl_down = False
                return
            state = get_state()
            is_dictating = state.get("is_dictating", False)

            if is_dictating:
                # STRICT SPECIFICATION DURING ACTIVE DICTATION:
                # The conclusion or closing of listening MUST ONLY happen if:
                # - Right Alt key is released, OR
                # - Right Control key is released, OR
                # - Right Control + Alt combo is released
                # Any other key (Left Alt e.g. Alt+Tab, Left Ctrl e.g. Ctrl+C, Shift, etc.) is strictly bypassed!
                is_r_alt = is_alt_r(key)
                is_r_ctrl = is_ctrl_r(key)

                if is_r_alt or is_r_ctrl:
                    if is_any_alt(key):
                        alt_down = False
                    if is_any_ctrl(key):
                        ctrl_down = False
                    ctrl_alt_combo = False
                    super_alt_combo = False
                    shift_alt_combo = False
                    combo_cancelled = False
                    alt_r_pressed_alone = False

                    if now - last_trigger_time >= 0.25:
                        last_trigger_time = now
                        key_label = "Right Alt" if is_r_alt else "Right Control"
                        print(f"[Daemon] {key_label} release during active dictation -> Concluding voice dictation...", flush=True)
                        threading.Thread(target=trigger_universal_toggle, daemon=True).start()
                    return
                else:
                    # Non-conclusion key released during active dictation (e.g. Left Alt from Alt+Tab, Left Ctrl, Shift)
                    # Reset internal tracking without interrupting speech listening!
                    if is_super(key):
                        super_down = False
                        super_alt_combo = False
                    elif is_any_shift(key):
                        shift_down = False
                        shift_alt_combo = False
                    elif is_any_ctrl(key):
                        ctrl_down = False
                        ctrl_alt_combo = False
                    elif is_any_alt(key):
                        alt_down = False
                        ctrl_alt_combo = False
                        super_alt_combo = False
                        shift_alt_combo = False
                    combo_cancelled = False
                    return

            if is_super(key):
                super_down = False
                if super_alt_combo:
                    super_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Super + Alt detected -> Toggling Direct Obsidian Note Capture...", flush=True)
                        threading.Thread(target=trigger_note_toggle, daemon=True).start()
                    combo_cancelled = False
                    return

            elif is_any_shift(key):
                shift_down = False
                if shift_alt_combo:
                    shift_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Alt + Shift detected -> Toggling Universal Voice Dictation (Normal)...", flush=True)
                        threading.Thread(target=trigger_universal_toggle, daemon=True).start()
                    combo_cancelled = False
                    return
                combo_cancelled = False
                # Single Shift release: DO NOTHING (normal Shift)

            elif is_any_ctrl(key):
                ctrl_down = False
                if ctrl_alt_combo:
                    ctrl_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Control + Alt detected -> Toggling Universal Real-Time Streaming Dictation...", flush=True)
                        threading.Thread(target=trigger_universal_realtime_toggle, daemon=True).start()
                    combo_cancelled = False
                    return
                combo_cancelled = False
                # Single Control release: DO NOTHING (normal Control behavior preserved)

            elif is_any_alt(key):
                alt_down = False
                if super_alt_combo:
                    super_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Super + Alt detected (Alt released) -> Toggling Direct Obsidian Note Capture...", flush=True)
                        threading.Thread(target=trigger_note_toggle, daemon=True).start()
                    combo_cancelled = False
                    return
                elif ctrl_alt_combo:
                    ctrl_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Control + Alt detected -> Toggling Universal Real-Time Streaming Dictation...", flush=True)
                        threading.Thread(target=trigger_universal_realtime_toggle, daemon=True).start()
                    combo_cancelled = False
                    return
                elif shift_alt_combo:
                    shift_alt_combo = False
                    if not combo_cancelled and now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                        last_trigger_time = now
                        print("[Daemon] Alt + Shift detected -> Toggling Universal Voice Dictation (Normal)...", flush=True)
                        threading.Thread(target=trigger_universal_toggle, daemon=True).start()
                    combo_cancelled = False
                    return
                else:
                    if is_alt_r(key):
                        if now - last_trigger_time >= DEBOUNCE_RIGHT_ALT_SECONDS:
                            last_trigger_time = now
                            print("[Daemon] Right Alt release detected -> Toggling Universal Voice Bridge...", flush=True)
                            threading.Thread(target=trigger_universal_toggle, daemon=True).start()
                    alt_r_pressed_alone = False
                    combo_cancelled = False
                    return

        except Exception as e:
            print(f"[Daemon] Release event error: {e}", flush=True)

    while True:
        try:
            with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
                listener.join()
        except Exception as e:
            print(f"[Daemon] Listener connection dropped: {e}. Reconnecting in 2 seconds...", flush=True)
            time.sleep(2)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].lower() in ("--daemon", "-d"):
        run_daemon()
    elif len(sys.argv) > 1 and sys.argv[1].lower() in ("--universal", "-u"):
        trigger_universal_toggle()
    elif len(sys.argv) > 1 and sys.argv[1].lower() in ("--recall", "-r"):
        trigger_quick_recall()
    elif len(sys.argv) > 1 and sys.argv[1].lower() in ("--settings", "-s"):
        trigger_settings_gui()
    else:
        trigger_cli_toggle()
