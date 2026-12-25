#!/usr/bin/env python3
"""
Elite Minimalist Whisper Flow On-Screen HUD Overlay for Antigravity Voice Dictation.
Features:
- Main 410x46 capsule with 5-bar Wispr Flow waveform and backward countdown timer.
- Integrated Drop-Down Text Drawer: Slides down smoothly from the bottom edge of the capsule
  when speech is recognized, streaming words letter-by-letter with typewriter pacing and pulsing cursor.
- Seamless Retraction ("Digestion"): Drawer smoothly animates back into the main capsule when
  transcription begins, creating a physical sensation that the text has been absorbed and processed.
"""

import os
import sys
import time
import math
import signal
import threading
import subprocess
from typing import Optional
import cairo
import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo

from hud_animations import draw_animated_waveform, get_theme_count
from hud_mic import MicLevelMonitor
from hud_shatter import SHATTER_DURATION_S, spawn_shatter_particles, draw_shatter_particles

ELEMENT_THEMES = {
    "water": {
        "name": "Hydro Flow",
        "top_color": (0.22, 0.74, 0.97, 0.44),
        "bot_color": (0.01, 0.45, 0.80, 0.62),
        "crest_glow": (0.65, 0.90, 1.0, 0.65),
        "aura": (0.15, 0.75, 1.0),
        "particle_color": (0.22, 0.74, 0.97),
        "particle_type": "droplet"
    },
    "fire": {
        "name": "Ignition Ember",
        "top_color": (0.98, 0.55, 0.20, 0.48),
        "bot_color": (0.85, 0.18, 0.12, 0.65),
        "crest_glow": (1.0, 0.80, 0.40, 0.65),
        "aura": (1.0, 0.45, 0.15),
        "particle_color": (1.0, 0.68, 0.22),
        "particle_type": "spark"
    },
    "air": {
        "name": "Aura Breeze",
        "top_color": (0.88, 0.95, 1.0, 0.40),
        "bot_color": (0.55, 0.82, 0.98, 0.55),
        "crest_glow": (1.0, 1.0, 1.0, 0.70),
        "aura": (0.75, 0.90, 1.0),
        "particle_color": (0.90, 0.96, 1.0),
        "particle_type": "wisp"
    },
    "lightning": {
        "name": "Volt Tempest",
        "top_color": (0.85, 0.92, 1.0, 0.60),
        "bot_color": (0.35, 0.25, 0.95, 0.75),
        "crest_glow": (0.95, 0.98, 1.0, 0.95),
        "aura": (0.60, 0.75, 1.0),
        "particle_color": (0.85, 0.92, 1.0),
        "particle_type": "spark"
    },
    "cosmos": {
        "name": "Astral Void",
        "top_color": (0.65, 0.35, 0.98, 0.46),
        "bot_color": (0.28, 0.18, 0.75, 0.65),
        "crest_glow": (0.85, 0.65, 1.0, 0.65),
        "aura": (0.68, 0.40, 1.0),
        "particle_color": (0.82, 0.60, 1.0),
        "particle_type": "star"
    },
    "flora": {
        "name": "Emerald Bloom",
        "top_color": (0.20, 0.85, 0.55, 0.46),
        "bot_color": (0.02, 0.50, 0.32, 0.65),
        "crest_glow": (0.60, 1.0, 0.75, 0.65),
        "aura": (0.20, 0.88, 0.50),
        "particle_color": (0.30, 0.92, 0.58),
        "particle_type": "spore"
    },
    "supernova": {
        "name": "Solar Magma",
        "top_color": (1.0, 0.72, 0.20, 0.60),
        "bot_color": (0.95, 0.20, 0.05, 0.85),
        "crest_glow": (1.0, 0.95, 0.60, 0.95),
        "aura": (1.0, 0.40, 0.10),
        "particle_color": (1.0, 0.80, 0.30),
        "particle_type": "plasma"
    },
    "ice": {
        "name": "Glacial Frost",
        "top_color": (0.75, 0.92, 1.0, 0.55),
        "bot_color": (0.15, 0.45, 0.85, 0.75),
        "crest_glow": (0.90, 0.98, 1.0, 0.95),
        "aura": (0.45, 0.80, 1.0),
        "particle_color": (0.80, 0.95, 1.0),
        "particle_type": "crystal"
    },
    "aurora": {
        "name": "Polar Aurora",
        "top_color": (0.18, 0.96, 0.72, 0.52),
        "bot_color": (0.36, 0.24, 0.88, 0.70),
        "crest_glow": (0.55, 1.0, 0.88, 0.85),
        "aura": (0.20, 0.94, 0.74),
        "particle_color": (0.45, 1.0, 0.86),
        "particle_type": "wisp"
    },
    "prism": {
        "name": "Prism Spectrum",
        "top_color": (0.98, 0.42, 0.78, 0.50),
        "bot_color": (0.28, 0.68, 1.0, 0.68),
        "crest_glow": (1.0, 0.94, 0.82, 0.90),
        "aura": (0.78, 0.56, 1.0),
        "particle_color": (1.0, 0.85, 0.95),
        "particle_type": "crystal"
    },
    "radar": {
        "name": "Sonar Pulse",
        "top_color": (0.12, 0.92, 0.68, 0.48),
        "bot_color": (0.02, 0.42, 0.36, 0.72),
        "crest_glow": (0.52, 1.0, 0.82, 0.92),
        "aura": (0.16, 0.92, 0.66),
        "particle_color": (0.40, 1.0, 0.78),
        "particle_type": "spore"
    },
    # [DEPRECATED / COMMENTED OUT PER USER DE-BLOAT]
    # "matrix": {
    #     "name": "Cyber Glitch",
    #     "top_color": (0.10, 0.98, 0.45, 0.60),
    #     "bot_color": (0.02, 0.45, 0.18, 0.80),
    #     "crest_glow": (0.40, 1.0, 0.65, 0.95),
    #     "aura": (0.05, 1.0, 0.40),
    #     "particle_color": (0.20, 1.0, 0.50),
    #     "particle_type": "voxel"
    # },
    # "sandstorm": {
    #     "name": "Temporal Dune",
    #     "top_color": (0.95, 0.80, 0.45, 0.55),
    #     "bot_color": (0.75, 0.48, 0.15, 0.75),
    #     "crest_glow": (1.0, 0.90, 0.65, 0.85),
    #     "aura": (0.90, 0.65, 0.25),
    #     "particle_color": (0.95, 0.82, 0.45),
    #     "particle_type": "sand"
    # },
    "singularity": {
        "name": "Dark Singularity",
        "top_color": (0.55, 0.20, 0.95, 0.60),
        "bot_color": (0.12, 0.05, 0.40, 0.85),
        "crest_glow": (0.85, 0.55, 1.0, 0.95),
        "aura": (0.65, 0.25, 1.0),
        "particle_color": (0.80, 0.45, 1.0),
        "particle_type": "quantum"
    },
    "rain": {
        "name": "Monsoon Deluge",
        "top_color": (0.30, 0.70, 0.95, 0.50),
        "bot_color": (0.05, 0.25, 0.55, 0.75),
        "crest_glow": (0.75, 0.92, 1.0, 0.85),
        "aura": (0.20, 0.65, 0.95),
        "particle_color": (0.45, 0.80, 1.0),
        "particle_type": "raindrop"
    }
}

class _NoopWin:
    def get_visible(self):
        return False
    def get_window(self):
        return None
    def hide(self):
        pass
    def destroy(self):
        pass


class ScreenDimmerOverlay:
    """Lightweight no-op stub: fullscreen dimmer & storm theater removed for embedded VTE speed."""
    def __init__(self, enabled: bool = False, hud=None, opacity: float = 0.0):
        self.enabled = False
        self.hud = hud
        self.opacity = 0.0
        self.alpha = 0.0
        self.target_alpha = 0.0
        self.first_paint_done = True
        self.full_opacity_start_time = None
        self.win = _NoopWin()

    def set_opacity(self, opacity: float):
        pass

    def on_tick(self, dt: float):
        pass

    def set_active(self, active: bool, hud_win=None, instant: bool = True):
        self.alpha = 0.0
        self.target_alpha = 0.0

    def restore_dimmer(self, hud_win=None):
        pass

    def close(self):
        pass


class WhisperFlowHud:
    def __init__(self, raw_mode="Alt", force_no_dim: bool = False):
        self._force_no_dim = bool(force_no_dim)
        raw_lower = str(raw_mode).lower()
        if "shift" in raw_lower:
            self.mode_key = "Shift+Alt"
        elif "ctrl" in raw_lower and "alt" in raw_lower:
            self.mode_key = "Ctrl+Alt"
        elif "ctrl" in raw_lower:
            self.mode_key = "Ctrl"
        else:
            self.mode_key = "Alt"

        self.state = "connecting"  # "connecting", "listening", "transcribing", "retrying", "pasted"
        self.status_message = "Connecting to voice engine..."
        self.previous_status_message = ""
        self.message_transition_progress = 1.0
        self.word_count = 0
        self.char_count = 0
        self.speech_start_time: Optional[float] = None
        self.listening_start_time: Optional[float] = None
        self.last_speech_time = time.time()
        self.smooth_wpm: float = 0.0
        self.active_speaking_seconds: float = 0.0
        self.last_tick_time: float = time.time()
        self.frozen_wpm: Optional[int] = None
        self.t_start = time.time()

        # Clean Telemetry & Note Mode
        self.wpm = 0
        self.wpm_delta = 0
        self.avg_wpm = 0
        self.seconds_left = 0
        self.anim_index = 0
        self.is_note_mode = False
        self.is_mic_muted = False
        self.mute_btn_rect = None
        self._last_moved_y: Optional[int] = None

        # Real-time multi-stage loading progress & liquid wave dynamics
        self.progress = 0.0          # Target progress (0.0 to 1.0)
        self.smooth_progress = 0.0   # Spring-interpolated progress for buttery smooth fluid dynamics
        self.progress_stage = ""     # Human-readable pipeline stage description
        self.progress_visible = False
        # Animated transcribing word counter: climbs 0 -> word_count paced by
        # smooth_progress, never jumping straight to the total. Display only;
        # self.word_count remains the true total used for WPM/pasted state.
        self.display_word_count = 0
        self.pasted_time: Optional[float] = None
        self.droplets = []           # Droplet particle system: [{x, y, vx, vy, r, alpha, decay, col}]
        self.bubble_pop = 0.0        # Bubble pop elastic pulse (1.0 -> 0.0)
        self.has_splashed = False    # Prevent duplicate droplet explosions

        # Real-time direct typing mode (collapses text preview drawer)
        try:
            from config import ENABLE_REALTIME_TYPING
            self.realtime_mode = bool(ENABLE_REALTIME_TYPING)
        except Exception:
            self.realtime_mode = False

        # Active Microphone & Symmetrical Top Attached Pill
        self.mic_name = "Built-in Audio"
        try:
            from platforms import get_platform_adapter
            _plat = get_platform_adapter()
            self.mic_name = _plat.get_active_microphone_name()
        except Exception:
            pass

        self.top_drawer_progress = 0.0          # 0.0 = fully retracted into capsule, 1.0 = fully extended
        self.target_top_drawer_progress = 1.0   # Unfolds when listening/recording
        self.max_top_height = 24.0
        self.top_pill_width = 240.0

        # Transient Dynamic Island Branding Sequence State
        self.branding_phase = "idle"  # "idle", "down_to_powered", "show_powered", "down_to_created", "show_created", "down_to_site", "show_site", "down_to_mic"
        self.branding_phase_timer = 0.0
        self.branding_label = ""
        self.branding_has_dot = True
        self.branding_triggered_this_session = False
        self.session_count = 0
        self.sessions_since_last_branding = 0
        self.branding_cooldown = 6
        self.branding_target_time: Optional[float] = None

        # Physical Elastic Recoil Squeeze on Conclusion
        self.recoil_start_time: Optional[float] = None

        # Typewriter & Attached Drop-Down Drawer State
        self.target_stream_text = ""
        self.displayed_stream_text = ""
        self.drawer_progress = 0.0          # 0.0 = fully retracted, 1.0 = fully extended
        self.target_drawer_progress = 0.0   # Target for smooth spring animation
        self.typewriter_ticks = 0
        self.last_char_advance_time = time.time()

        # HUD Docking & Vertical Transition State:
        # 0.0 = Floating elevated listening position, 1.0 = Docked on top of taskbar
        self.dock_progress = 1.0            # Start docked at taskbar, smoothly animates up on entrance
        self.target_dock_progress = 0.0     # Smoothly animate up to elevated listening position
        self.transcribe_start_time: Optional[float] = None
        self.base_x = 0
        self.docked_y = 0
        self.listening_y = 0

        # Window dimensions (side margins are click-through; capsule stays dead-center on screen)
        self.total_width = 580
        self.capsule_width = 410
        self.capsule_height = 46
        self.capsule_x = (self.total_width - self.capsule_width) // 2
        self.capsule_y = 44.0
        self.drawer_width = 390
        self.drawer_x = (self.total_width - self.drawer_width) // 2
        self.max_drawer_height = 32.0
        self.total_height = 146

        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_decorated(False)
        self.win.set_keep_above(True)
        self.win.set_accept_focus(False)
        self.win.set_focus_on_map(False)
        self.win.set_skip_taskbar_hint(True)
        self.win.set_skip_pager_hint(True)
        self.win.set_app_paintable(True)
        self.win.set_resizable(False)
        self.win.stick()

        screen = self.win.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.win.set_visual(visual)

        self.darea = Gtk.DrawingArea()
        self.darea.set_size_request(self.total_width, self.total_height)
        self.darea.connect("draw", self.on_draw)
        self.win.add(self.darea)

        self.win.show_all()
        self._reposition()

        # Input handling: allow clicks on the HUD capsule & top mic pill, passthrough elsewhere
        self.darea.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.darea.connect("button-press-event", self.on_button_press)
        self.win.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.win.connect("button-press-event", self.on_button_press)
        self._last_top_pill_rect = None
        self._last_input_shape_key = None
        self.win.connect("realize", lambda w: self._update_input_shape())
        self._update_input_shape()

        # Cinematic Screen Dimmer Focus & Elemental Themes
        if self._force_no_dim:
            self.enable_dimming = False
        else:
            try:
                from config import ENABLE_CINEMATIC_DIMMING, DIMMER_OPACITY_PERCENT
                self.enable_dimming = bool(ENABLE_CINEMATIC_DIMMING)
                self.dimmer_opacity = float(DIMMER_OPACITY_PERCENT) / 100.0
            except Exception:
                self.enable_dimming = True
                self.dimmer_opacity = 0.98
        if not hasattr(self, "dimmer_opacity"):
            self.dimmer_opacity = 0.98

        self.element_theme = "water"
        self.air_angle = 0.0
        self.air_y_offset = 0.0
        self.air_x_offset = 0.0
        self.first_paint_done = False
        self._notified_ready = False
        self.dimmer = ScreenDimmerOverlay(enabled=self.enable_dimming, hud=self, opacity=self.dimmer_opacity)
        self.dimmer.set_active(True, hud_win=self.win)
        try:
            gdk_hud = self.win.get_window()
            if gdk_hud:
                gdk_hud.raise_()
        except Exception:
            pass
        # Celebration bubble pruned (minimalist zero-bloat architecture)

        # Real-time initiation telemetry (single running average persisted on disk)
        self.init_start_time = time.time()
        try:
            from prompt_history import prompt_history
            self.expected_init_duration = prompt_history.get_average_initiation_time()
        except Exception:
            self.expected_init_duration = 2.0

        # Dynamic Air Element Buffeting Tilt & Displacement
        self.air_angle = 0.0
        self.air_y_offset = 0.0
        self.air_x_offset = 0.0

        # 55 FPS animation loop (18ms)
        self._mic_monitor = MicLevelMonitor()
        self._tick_count = 0
        self.listening_timer_start = None
        self.typewriter_char_interval = 0.052  # Fixed ~230 WPM constant letter-by-letter cadence
        self._last_char_reveal_ts = 0.0
        self._newly_revealed_count = 0
        self._cursor_smooth_x = None
        self._stream_scroll_x = 0.0
        # Startup latency telemetry badge (shown to the RIGHT of the Alt button for 10s)
        self.init_stats_label = ""
        self.init_stats_shown_at = 0.0
        self.init_stats_until = 0.0
        self.init_stats_color = (0.20, 0.92, 0.55)
        self._schedule_branding_for_session(increment=True)
        # Thanos shatter close state
        self._shatter_active = False
        self._shatter_start = 0.0
        self._shatter_particles = []
        self.anim_timer = GLib.timeout_add(33, self.on_tick)  # 30 FPS (CPU-friendly, silky smooth)

        signal.signal(signal.SIGUSR1, self._on_sigusr1)
        signal.signal(signal.SIGTERM, self._on_sigterm)
        signal.signal(signal.SIGINT, self._on_sigterm)

    def check_and_notify_ready(self):
        """Signals READY over stdout strictly when BOTH dark screen dimmer and HUD have painted their first frame."""
        if hasattr(self, "_notified_ready") and self._notified_ready:
            return
        dimmer_ready = True
        if hasattr(self, "dimmer") and self.dimmer.enabled:
            dimmer_ready = getattr(self.dimmer, "first_paint_done", False)

        if getattr(self, "first_paint_done", False) and dimmer_ready:
            self._notified_ready = True
            try:
                sys.stdout.write("READY\n")
                sys.stdout.flush()
            except Exception:
                pass

    def get_hud_screen_bounds(self):
        """Returns (cx, cy, cap_x, cap_y, cap_w, cap_h) in absolute screen coordinates."""
        try:
            wx, wy = self.win.get_position()
        except Exception:
            wx = self.base_x
            wy = int(self.listening_y + self.dock_progress * (self.docked_y - self.listening_y))

        curr_drw_h = self.max_drawer_height * self.drawer_progress
        total_capsule_h = self.capsule_height + curr_drw_h
        cap_x = wx + self.capsule_x
        cap_y = wy + self.capsule_y
        cap_w = self.capsule_width
        cap_h = total_capsule_h
        cx = cap_x + (cap_w / 2.0)
        cy = cap_y + (cap_h / 2.0)
        return cx, cy, cap_x, cap_y, cap_w, cap_h

    def _reposition(self):
        screen = Gdk.Screen.get_default()
        display = screen.get_display() if screen else Gdk.Display.get_default()
        monitor = None
        if display:
            seat = display.get_default_seat()
            pointer = seat.get_pointer() if seat else None
            if pointer:
                try:
                    screen_p, px, py = pointer.get_position()
                    monitor = display.get_monitor_at_point(px, py)
                except Exception:
                    pass
            if not monitor:
                monitor = display.get_primary_monitor() or (display.get_monitor(0) if display.get_n_monitors() > 0 else None)

        if monitor:
            workarea = monitor.get_workarea()
        else:
            workarea = Gdk.Rectangle()
            workarea.x = 0
            workarea.y = 0
            workarea.width = screen.get_width() if screen else 1920
            workarea.height = screen.get_height() if screen else 1080

        taskbar_top = workarea.y + workarea.height
        self.base_x = workarea.x + (workarea.width - self.total_width) // 2

        # Docked position: bottom edge of capsule flush against physical screen / taskbar bottom
        capsule_bottom = int(self.capsule_y + self.capsule_height + 4)
        self.docked_y = taskbar_top - capsule_bottom

        # Elevated listening position: comfortable floating height above taskbar
        self.listening_y = max(workarea.y + 40, taskbar_top - self.total_height - 90)

        curr_y = int(self.listening_y + self.dock_progress * (self.docked_y - self.listening_y))
        self.win.move(self.base_x, curr_y)

    def set_status_message(self, message: str):
        msg = str(message).strip() if message else ""
        if not msg or msg == self.status_message:
            return
        self.previous_status_message = self.status_message
        self.status_message = msg
        self.message_transition_progress = 0.0

    def on_tick(self):
        if getattr(self, "_shatter_active", False):
            elapsed = time.monotonic() - self._shatter_start
            self.darea.queue_draw()
            if elapsed >= SHATTER_DURATION_S + 0.16:
                self._shatter_active = False
                self.close()
                return False
            return True
        self._tick_count = getattr(self, "_tick_count", 0) + 1
        # Keep HUD topmost without hammering Xorg re-stack 30x/sec (~every 0.5s)
        if self._tick_count % 15 == 1:
            try:
                gdk_hud = self.win.get_window()
                if gdk_hud:
                    gdk_hud.raise_()
            except Exception:
                pass
        # Live mic level monitor active strictly while listening & unmuted
        if hasattr(self, "_mic_monitor"):
            if self.state == "listening" and not getattr(self, "is_mic_muted", False):
                self._mic_monitor.start()
            else:
                self._mic_monitor.stop()
        # Latch monotonic listening timer on entry to listening state
        if self.state == "listening":
            if getattr(self, "listening_timer_start", None) is None:
                self.listening_timer_start = time.monotonic()
        else:
            if self.state in ("connecting", "connecting_finish"):
                self.listening_timer_start = None
        now = time.time()
        dt = (now - self.last_tick_time) if self.last_tick_time > 0 else 0.025
        self.last_tick_time = now

        # Smooth status message vertical cross-fade transition (calm, legible)
        if self.message_transition_progress < 1.0:
            self.message_transition_progress = min(1.0, self.message_transition_progress + (dt / 0.22))

        # Advance initiation progress bar smoothly based on rolling average telemetry
        if self.state == "connecting" and hasattr(self, "init_start_time"):
            elapsed = now - self.init_start_time
            if self.expected_init_duration > 0 and self.progress < 1.0:
                ratio = elapsed / self.expected_init_duration
                if ratio < 0.90:
                    self.progress = ratio
                else:
                    # Gentle asymptotic progression while waiting for recording to be verified
                    self.progress = 0.90 + 0.08 * (1.0 - math.exp(-3.0 * (ratio - 0.90)))

                # If still on the first text, advance gracefully to "Initializing..." at halfway
                if "connecting" in self.status_message.lower():
                    if ratio >= 0.50:
                        self.set_status_message("Initializing...")

        if self.state == "connecting_finish":
            # Fluidly glide the remaining fraction to 1.0 in ~140ms
            self.smooth_progress += (1.0 - self.smooth_progress) * 0.35
            if self.smooth_progress >= 0.992:
                self.smooth_progress = 1.0
                self.progress_visible = False
                self.state = "listening"
                self.set_status_message("Listening")
                if hasattr(self, "dimmer") and self.dimmer.enabled:
                    self.dimmer.target_alpha = 0.0

        # Accumulate active speech duration strictly during active speech:
        if self.state == "listening" and self.speech_start_time is not None:
            time_since_speech = now - self.last_speech_time
            if time_since_speech < 0.8:
                self.active_speaking_seconds += dt
            # When speech stops / muted / thinking (waveform becomes flat), 100% exclude passive time!

        # Random occasional dynamic island branding trigger during sustained listening
        if self.state == "listening" and not getattr(self, "branding_triggered_this_session", False) and getattr(self, "branding_phase", "idle") == "idle":
            target_t = getattr(self, "branding_target_time", None)
            if target_t and self.listening_start_time:
                elapsed = now - self.listening_start_time
                if elapsed >= target_t:
                    self.branding_triggered_this_session = True
                    self._reset_branding_counter()
                    self.start_branding_sequence()

        # Dynamic Island Branding Micro-Pill Morph State Machine
        if getattr(self, "branding_phase", "idle") == "down_to_powered":
            self.target_top_drawer_progress = 0.0
            if self.top_drawer_progress <= 0.03:
                self.branding_phase = "show_powered"
                self.branding_label = "POWERED BY ANTIGRAVITY"
                self.branding_has_dot = True
                self.branding_phase_timer = now
                self.target_top_drawer_progress = 1.0

        elif getattr(self, "branding_phase", "idle") == "show_powered":
            self.target_top_drawer_progress = 1.0
            if now - getattr(self, "branding_phase_timer", now) >= 10.0:
                self.branding_phase = "down_to_created"
                self.target_top_drawer_progress = 0.0

        elif getattr(self, "branding_phase", "idle") == "down_to_created":
            self.target_top_drawer_progress = 0.0
            if self.top_drawer_progress <= 0.03:
                self.branding_phase = "show_created"
                self.branding_label = "CREATED BY Kvc"
                self.branding_has_dot = False
                self.branding_phase_timer = now
                self.target_top_drawer_progress = 1.0

        elif getattr(self, "branding_phase", "idle") == "show_created":
            self.target_top_drawer_progress = 1.0
            if now - getattr(self, "branding_phase_timer", now) >= 10.0:
                self.branding_phase = "down_to_site"
                self.target_top_drawer_progress = 0.0

        elif getattr(self, "branding_phase", "idle") == "down_to_site":
            self.target_top_drawer_progress = 0.0
            if self.top_drawer_progress <= 0.03:
                self.branding_phase = "show_site"
                self.branding_label = "www.batch-man.com"
                self.branding_has_dot = False
                self.branding_phase_timer = now
                self.target_top_drawer_progress = 1.0

        elif getattr(self, "branding_phase", "idle") == "show_site":
            self.target_top_drawer_progress = 1.0
            if now - getattr(self, "branding_phase_timer", now) >= 5.0:
                self.branding_phase = "down_to_mic"
                self.target_top_drawer_progress = 0.0

        elif getattr(self, "branding_phase", "idle") == "down_to_mic":
            self.target_top_drawer_progress = 0.0
            if self.top_drawer_progress <= 0.03:
                self.branding_phase = "idle"
                self.branding_label = ""
                self.branding_has_dot = True
                if self.state in ("listening", "connecting", "connecting_finish"):
                    self.target_top_drawer_progress = 1.0

        # 0. Animate top attached mic pill slide in / out smoothly (exponential spring ease)
        if abs(self.top_drawer_progress - self.target_top_drawer_progress) > 0.005:
            self.top_drawer_progress += (self.target_top_drawer_progress - self.top_drawer_progress) * 0.16
        else:
            self.top_drawer_progress = self.target_top_drawer_progress

        # 1. Animate drawer slide in / out smoothly (exponential spring ease)
        if abs(self.drawer_progress - self.target_drawer_progress) > 0.005:
            self.drawer_progress += (self.target_drawer_progress - self.drawer_progress) * 0.16
        else:
            self.drawer_progress = self.target_drawer_progress

        # Keep X11 input hit-region tightly synced to the visible HUD shape (no X11 call if unchanged)
        self._update_input_shape()

        # 2. Smoothly animate HUD vertical docking (elevated listening <-> taskbar docked)
        # Elevated during connecting, listening, and transcribing animation!
        # ONLY dock flush against the physical bottom when state is "pasted" after transcribing animation!
        if self.state == "pasted":
            self.target_dock_progress = 1.0
        else:
            self.target_dock_progress = 0.0

        # Smooth framerate-independent vertical easing
        ease_speed = 1.0 - math.exp(-7.5 * dt)
        if abs(self.dock_progress - self.target_dock_progress) > 0.002:
            self.dock_progress += (self.target_dock_progress - self.dock_progress) * ease_speed
            curr_y = int(self.listening_y + self.dock_progress * (self.docked_y - self.listening_y))
            if curr_y != self._last_moved_y:
                self._last_moved_y = curr_y
                self.win.move(self.base_x, curr_y)
        elif self.dock_progress != self.target_dock_progress:
            self.dock_progress = self.target_dock_progress
            curr_y = int(self.listening_y + self.dock_progress * (self.docked_y - self.listening_y))
            if curr_y != self._last_moved_y:
                self._last_moved_y = curr_y
                self.win.move(self.base_x, curr_y)

        # 3. Apple-Smooth Constant-WPM Letter-by-Letter Typewriter (~230 WPM, micro-fade + glide)
        tgt_len = len(self.target_stream_text)
        cur_len = len(self.displayed_stream_text)
        char_interval = getattr(self, "typewriter_char_interval", 0.052)

        if cur_len < tgt_len:
            elapsed = now - self.last_char_advance_time
            if elapsed >= char_interval:
                chars_to_advance = min(2, int(elapsed / char_interval))
                self.displayed_stream_text = self.target_stream_text[:min(tgt_len, cur_len + chars_to_advance)]
                self.last_char_advance_time = now
                self._last_char_reveal_ts = time.monotonic()
                self._newly_revealed_count = chars_to_advance
        elif cur_len > tgt_len:
            self.displayed_stream_text = self.target_stream_text
            self.last_char_advance_time = now
            self._newly_revealed_count = 0
        else:
            self.last_char_advance_time = now

        # 4. Trigger drawer drop-down when user starts speaking in listening mode,
        # and retract whenever not in listening mode (transcribing, pasted, connecting, etc.)
        if self.realtime_mode:
            self.target_drawer_progress = 0.0
            self.drawer_progress = 0.0
        elif self.state == "listening":
            if len(self.displayed_stream_text) > 0 and self.dock_progress < 0.40:
                self.target_drawer_progress = 1.0
            else:
                self.target_drawer_progress = 0.0
        else:
            self.target_drawer_progress = 0.0

        if self.state == "listening" and self.dock_progress < 0.40:
            self.target_top_drawer_progress = 1.0
        else:
            self.target_top_drawer_progress = 0.0

        # 5. Smooth progress interpolation (instant readiness once pitch-black dimmer is active)
        dimmer_ready = True
        if hasattr(self, "dimmer") and self.dimmer.enabled and self.state == "transcribing":
            if self.dimmer.alpha < 0.95:
                dimmer_ready = False

        if self.state == "pasted":
            self.smooth_progress = 1.0
        elif self.state == "transcribing" and not dimmer_ready:
            # Staged step-by-step: Wait for pitch black screen to completely fade in AND hold for 0.5s before starting heavy destruction animations
            self.smooth_progress = 0.0
            self.t_start = time.time()
            self.transcribe_start_time = time.time()
        elif self.state == "error":
            self.smooth_progress = 0.0
            self.progress = 0.0
        elif self.state != "connecting_finish":
            if abs(self.smooth_progress - self.progress) > 0.001:
                rate = 0.28 if self.state == "connecting" else 0.16
                self.smooth_progress += (self.progress - self.smooth_progress) * rate
            else:
                self.smooth_progress = self.progress

        # 5b. Animated transcribing word counter (see _advance_display_word_count)
        if self.state == "transcribing":
            self._advance_display_word_count()

        # 6. Droplet particle physics simulation (gravity + air resistance + fade)
        if self.droplets:
            for d in list(self.droplets):
                d["x"] += d["vx"] * dt
                d["y"] += d["vy"] * dt
                d["vy"] += 280.0 * dt  # Gravitational pull downwards
                d["alpha"] -= d["decay"] * dt
                if d["alpha"] <= 0.01:
                    self.droplets.remove(d)

        # 7. Bubble pop elastic ripple decay
        if self.bubble_pop > 0.0:
            self.bubble_pop = max(0.0, self.bubble_pop - dt * 2.2)

        # 8. Auto-retract loading bar after paste duration
        if self.pasted_time and (now - self.pasted_time > 2.2):
            self.progress_visible = False

        # 9. Cinematic Spotlight Dimmer smooth transition
        if hasattr(self, "dimmer"):
            self.dimmer.on_tick(dt)

        self.darea.queue_draw()
        return True

    def set_anim_index(self, idx: int):
        """Sets active Wispr Flow waveform animation and aligns elemental aura."""
        self.anim_index = int(idx) % get_theme_count()
        elem_keys = list(ELEMENT_THEMES.keys())
        self.element_theme = elem_keys[self.anim_index % len(elem_keys)]
        if self.element_theme == "air":
            import random
            self.air_angle = random.choice([-1.0, 1.0]) * random.uniform(0.08, 0.18)
            self.air_y_offset = random.uniform(18.0, 36.0)
            self.air_x_offset = random.choice([-1.0, 1.0]) * random.uniform(8.0, 20.0)
        else:
            self.air_angle = 0.0
            self.air_y_offset = 0.0
            self.air_x_offset = 0.0
        self.darea.queue_draw()

    def set_element_theme(self, theme_name: str):
        """Sets active elemental animation theme (water, fire, air, cosmos, flora)."""
        t_key = str(theme_name).lower().strip()
        if t_key in ELEMENT_THEMES:
            self.element_theme = t_key
            self.darea.queue_draw()

    def set_dimming(self, enabled: bool):
        """Enables or disables cinematic screen spotlight dimming."""
        if getattr(self, "_force_no_dim", False):
            enabled = False
        self.enable_dimming = bool(enabled)
        if hasattr(self, "dimmer"):
            self.dimmer.enabled = self.enable_dimming
            if not self.enable_dimming:
                self.dimmer.set_active(False)
            elif self.state in ("connecting", "listening", "transcribing"):
                self.dimmer.set_active(True, hud_win=self.win)

    def set_enable_dimming(self, enabled: bool):
        self.set_dimming(enabled)

    def set_dimmer_active(self, active: bool):
        """Snaps dimmer on (True) or off (False) instantly."""
        if hasattr(self, "dimmer") and self.dimmer.enabled:
            if active:
                self.dimmer.restore_dimmer(hud_win=self.win)
            else:
                self.dimmer.set_active(False)

    def set_dimmer_opacity(self, opacity: float):
        """Sets the maximum dimmer opacity (0.05 to 1.0)."""
        self.dimmer_opacity = max(0.05, min(1.0, float(opacity)))
        if hasattr(self, "dimmer"):
            self.dimmer.set_opacity(self.dimmer_opacity)

    def set_mic_name(self, name: str):
        if name and name.strip():
            self.mic_name = name.strip()
            self.darea.queue_draw()

    def set_connecting(self, message: str = "Connecting to voice engine...", expected_duration: float = 2.0):
        """Sets connecting state while speech bridge establishes handshake with CLI."""
        if self.state not in ("connecting", "connecting_finish"):
            self.state = "connecting"
            self.init_start_time = time.time()
            self.progress = 0.0
            self.smooth_progress = 0.0
            if expected_duration > 0:
                self.expected_init_duration = max(0.4, float(expected_duration))
        self.set_status_message(message if message else "Connecting to voice engine...")
        self.progress_stage = "Connecting to speech engine..."
        self.progress_visible = True
        self.target_drawer_progress = 0.0
        self.target_top_drawer_progress = 1.0
        self.target_dock_progress = 0.0
        if hasattr(self, "dimmer"):
            if self.dimmer.enabled:
                self.dimmer.set_active(True, hud_win=self.win)
                self.dimmer.alpha = 1.0
                if hasattr(self.dimmer, "darea"):
                    self.dimmer.darea.queue_draw()
            else:
                self.dimmer.set_active(False)
        try:
            gdk_win = self.win.get_window()
            if gdk_win:
                gdk_win.raise_()
        except Exception:
            pass
        self.darea.queue_draw()

    def start_session(self, raw_mode: str = "Alt"):
        """Called when a new dictation session starts (seamlessly animates up from dock if already visible)."""
# Celebration bubble pruned
        # Sequential numerical rotation: advance to next animation theme for every turn
        self.anim_index = (getattr(self, "anim_index", 0) + 1) % get_theme_count()
        elem_keys = list(ELEMENT_THEMES.keys())
        self.element_theme = elem_keys[self.anim_index % len(elem_keys)]
        if self.element_theme == "air":
            import random
            self.air_angle = random.choice([-1.0, 1.0]) * random.uniform(0.08, 0.18)
            self.air_y_offset = random.uniform(18.0, 36.0)
            self.air_x_offset = random.choice([-1.0, 1.0]) * random.uniform(8.0, 20.0)
        else:
            self.air_angle = 0.0
            self.air_y_offset = 0.0
            self.air_x_offset = 0.0
        self.set_mode(raw_mode)
        self.state = "connecting"
        self.set_status_message("Connecting to voice engine...")
        self.init_start_time = time.time()
        try:
            from prompt_history import prompt_history
            self.expected_init_duration = prompt_history.get_average_initiation_time()
        except Exception:
            self.expected_init_duration = 2.0
        self.word_count = 0
        self.char_count = 0
        self.speech_start_time = None
        self.listening_start_time = None
        self.listening_timer_start = None
        self.last_speech_time = time.time()
        self.smooth_wpm = 0.0
        self.active_speaking_seconds = 0.0
        self.last_tick_time = time.time()
        self.frozen_wpm = None
        self.t_start = time.time()
        self.wpm = 0
        self.wpm_delta = 0
        self.avg_wpm = 0
        self.seconds_left = 0
        self.progress = 0.0
        self.smooth_progress = 0.0
        self.progress_stage = "Connecting to speech engine..."
        self.progress_visible = True
        self.pasted_time = None
        self.droplets = []
        self.bubble_pop = 0.0
        self.has_splashed = False
        self.target_stream_text = ""
        self.displayed_stream_text = ""
        self.target_drawer_progress = 0.0
        self.target_top_drawer_progress = 1.0
        # Smoothly animate up from docked taskbar position back to elevated listening position!
        self.target_dock_progress = 0.0
        self.session_count += 1
        self._schedule_branding_for_session(increment=True)
        self.recoil_start_time = None
        self._notified_ready = False
        self.first_paint_done = False
        if hasattr(self, "dimmer"):
            if self.dimmer.enabled:
                self.dimmer.first_paint_done = False
                self.dimmer.set_active(True, hud_win=self.win)
                self.dimmer.alpha = 1.0
                if hasattr(self.dimmer, "darea"):
                    self.dimmer.darea.queue_draw()
            else:
                self.dimmer.set_active(False)
        self.darea.queue_draw()

    def _advance_display_word_count(self):
        """Climb display_word_count toward total x bar fraction, one step at a
        time. Steps scale with the remaining gap (16%/tick, min 1) so a bar
        jump is caught up quickly without the counter jumping instantly."""
        total_words = max(0, int(self.word_count))
        if total_words <= 0:
            return
        self.display_word_count = min(self.display_word_count, total_words)
        bar_frac = min(1.0, max(0.0, self.smooth_progress))
        goal_words = total_words if bar_frac >= 0.98 else int(total_words * bar_frac)
        if self.display_word_count < goal_words:
            remaining_words = goal_words - self.display_word_count
            step_words = max(1, math.ceil(remaining_words * 0.16))
            self.display_word_count = min(goal_words, self.display_word_count + step_words)

    def set_transcribing(self, message=None):
        # Reset the animated counter only on entry (this is re-sent every poll)
        if self.state != "transcribing":
            self.display_word_count = 0
        self.state = "transcribing"
        self.set_status_message(str(message) if message else "")
        self.progress_visible = True
        if self.element_theme == "air":
            import random
            self.air_angle = random.choice([-1.0, 1.0]) * random.uniform(0.08, 0.18)
            self.air_y_offset = random.uniform(18.0, 36.0)
            self.air_x_offset = random.choice([-1.0, 1.0]) * random.uniform(8.0, 20.0)
        else:
            self.air_angle = 0.0
            self.air_y_offset = 0.0
            self.air_x_offset = 0.0
        # Freeze WPM instantly at the exact end of speech - transcription wait time must never dilute WPM!
        if self.smooth_wpm > 0 and self.frozen_wpm is None:
            self.frozen_wpm = int(round(self.smooth_wpm))
        # Retract top mic pill and bottom text drawer smoothly into capsule
        self.target_top_drawer_progress = 0.0
        self.branding_phase = "idle"
        self.branding_label = ""
        self.branding_target_time = None
        import random
        if random.random() < 0.65:
            self.recoil_start_time = time.time()
        self.target_drawer_progress = 0.0
        # Elevated listening position during transcription animation!
        self.target_dock_progress = 0.0
        self.transcribe_start_time = time.time()
        # Restore dimmer opacity during transcribing / background prompt clearing
        if hasattr(self, "dimmer") and self.dimmer.enabled:
            self.dimmer.restore_dimmer(hud_win=self.win)
        self.darea.queue_draw()

    def set_progress(self, val: float, stage: str = ""):
        """Sets target pipeline progress (0.0 to 1.0) with stage message."""
        v = float(val)
        if v >= 0.98:
            self.progress = 1.0
            self.smooth_progress = 1.0
        else:
            self.progress = max(0.0, min(1.0, v))
        if stage:
            self.progress_stage = str(stage)
        self.progress_visible = True
        if self.progress >= 0.999 and not self.has_splashed:
            self.spawn_droplets()
        self.darea.queue_draw()

    def spawn_droplets(self):
        """Spawns realistic elemental particles matching active theme."""
        import random
        self.has_splashed = True
        self.droplets = []
        mid_x = self.capsule_x + (self.capsule_width / 2.0)
        theme_cfg = ELEMENT_THEMES.get(self.element_theme, ELEMENT_THEMES["water"])
        col_rgb = theme_cfg.get("particle_color", (0.22, 0.74, 0.97))
        p_type = theme_cfg.get("particle_type", "droplet")

        for _ in range(24):
            x = self.capsule_x + random.uniform(20, self.capsule_width - 20)
            y = self.capsule_y + random.uniform(0, 8)
            # Lateral velocity angled outward from center
            vx = (x - mid_x) * random.uniform(0.18, 0.38) + random.uniform(-20, 20)
            # Upward bursting velocity
            vy = random.uniform(-135, -45)
            r = random.uniform(2.0, 4.5)
            decay = random.uniform(1.2, 2.0)
            self.droplets.append({
                "x": x, "y": y, "vx": vx, "vy": vy,
                "r": r, "alpha": 1.0, "decay": decay, "col": col_rgb, "type": p_type
            })
        self.bubble_pop = 1.0

    def set_retrying(self, message: str = "Retrying..."):
        self.state = "retrying"
        self.set_status_message(message)
        self.target_drawer_progress = 0.0
        self.target_top_drawer_progress = 0.0
        self.darea.queue_draw()

    def set_error(self, message: str = "No Speech Detected"):
        self.state = "error"
        self.set_status_message(str(message) if message else "No Speech Detected")
        self.progress_visible = False
        self.target_drawer_progress = 0.0
        self.target_top_drawer_progress = 0.0
        self.target_dock_progress = 0.0
        if hasattr(self, "dimmer") and self.dimmer.enabled:
            self.dimmer.set_active(False)
        self.darea.queue_draw()

    def set_mode(self, raw_mode: str):
        raw_lower = str(raw_mode).lower()
        if "shift" in raw_lower:
            self.mode_key = "Shift+Alt"
        elif "ctrl" in raw_lower and "alt" in raw_lower:
            self.mode_key = "Ctrl+Alt"
        elif "ctrl" in raw_lower:
            self.mode_key = "Ctrl"
        else:
            self.mode_key = "Alt"
        self.darea.queue_draw()

    def set_realtime_mode(self, enabled: bool):
        self.realtime_mode = bool(enabled)
        if self.realtime_mode:
            self.target_drawer_progress = 0.0
            self.drawer_progress = 0.0
        self.darea.queue_draw()

    def on_button_press(self, widget, event):
        if event.button == 1:  # Left click
            if not self._is_point_in_hud(event.x, event.y):
                return False
            print(f"[HUD] Click detected at ({event.x:.1f}, {event.y:.1f}) in state={self.state}", flush=True)
            if self.state in ("listening", "connecting", "connecting_finish"):
                self.toggle_mic_mute()
                return True
        return False

    def _apply_mic_mute_state(self, muted: bool):
        self.is_mic_muted = muted
        if self.is_mic_muted:
            self.set_status_message("Muted")
        else:
            self.set_status_message("Note Capture" if self.is_note_mode else "Listening")
        self.darea.queue_draw()
        return False

    def toggle_mic_mute(self):
        """Instant optimistic mute toggle (<1ms UI response) with background pactl reconciliation."""
        target_muted = not bool(getattr(self, "is_mic_muted", False))
        self._apply_mic_mute_state(target_muted)
        if hasattr(self, "_mic_monitor"):
            if target_muted:
                self._mic_monitor.stop()
            elif self.state == "listening":
                self._mic_monitor.start()

        mute_arg = "1" if target_muted else "0"

        def _worker():
            try:
                res = subprocess.run(
                    ["pactl", "set-source-mute", "@DEFAULT_SOURCE@", mute_arg],
                    check=False,
                    timeout=1.5,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if res.returncode != 0:
                    GLib.idle_add(self._apply_mic_mute_state, not target_muted)
                    return
                print(f"[HUD] Physical mic mute set: is_mic_muted={target_muted}", flush=True)
            except Exception as e:
                print(f"[HUD] Error toggling mic mute: {e}", flush=True)
                GLib.idle_add(self._apply_mic_mute_state, not target_muted)

        threading.Thread(target=_worker, daemon=True).start()

    def set_note_mode(self, is_note: bool):
        self.is_note_mode = bool(is_note)
        if self.state == "listening":
            if self.is_mic_muted:
                self.set_status_message("Muted")
            else:
                self.set_status_message("Note Capture" if self.is_note_mode else "Listening")
        self.darea.queue_draw()

    def start_branding_sequence(self):
        """Initiates transient Dynamic Island brand morphing cycle."""
        if self.branding_phase != "idle":
            return
        self.branding_phase = "down_to_powered"
        self.branding_phase_timer = time.time()
        self.target_top_drawer_progress = 0.0

    def _get_hud_hit_rects(self):
        """Returns tight integer rectangles covering only the visible HUD capsule and active pills."""
        curr_drw_h = self.max_drawer_height * self.drawer_progress if self.drawer_progress > 0.05 else 0.0
        cap_rect = (
            int(round(self.capsule_x)),
            int(round(self.capsule_y)),
            int(round(self.capsule_width)),
            int(round(self.capsule_height + curr_drw_h)),
        )
        rects = [cap_rect]
        if self.top_drawer_progress > 0.05 and self._last_top_pill_rect is not None:
            rects.append(self._last_top_pill_rect)
        return tuple(rects)

    @staticmethod
    def _point_in_rounded_rect(px: float, py: float, x: float, y: float, w: float, h: float, r: float) -> bool:
        if px < x or px > x + w or py < y or py > y + h:
            return False
        r = min(r, w / 2.0, h / 2.0)
        cx = min(max(px, x + r), x + w - r)
        cy = min(max(py, y + r), y + h - r)
        dx = px - cx
        dy = py - cy
        return (dx * dx + dy * dy) <= (r * r)

    def _is_point_in_hud(self, px: float, py: float) -> bool:
        """True only if (px, py) lies inside the visible rounded capsule or active top pill."""
        curr_drw_h = self.max_drawer_height * self.drawer_progress if self.drawer_progress > 0.05 else 0.0
        cap_r = self.capsule_height / 2.0
        if self._point_in_rounded_rect(
            px, py,
            self.capsule_x, self.capsule_y,
            self.capsule_width, self.capsule_height + curr_drw_h,
            cap_r,
        ):
            return True
        if self.top_drawer_progress > 0.05 and self._last_top_pill_rect is not None:
            tx, ty, tw, th = self._last_top_pill_rect
            if self._point_in_rounded_rect(px, py, tx, ty, tw, th, 10.0):
                return True
        return False

    def _update_input_shape(self):
        """Restricts X11 input hit-testing strictly to the visible HUD capsule and active top pill."""
        try:
            gdk_win = self.win.get_window()
            if not gdk_win:
                return
            rects = self._get_hud_hit_rects()
            if rects == self._last_input_shape_key:
                return
            region = cairo.Region()
            for rx, ry, rw, rh in rects:
                if rw > 0 and rh > 0:
                    region.union(cairo.RectangleInt(rx, ry, rw, rh))
            gdk_win.input_shape_combine_region(region, 0, 0)
            self._last_input_shape_key = rects
        except Exception:
            pass

    def set_stream_text(self, text: str):
        """Receives live generated prompt text."""
        new_text = text.strip()
        now = time.time()
        if new_text != self.target_stream_text:
            self.target_stream_text = new_text
            self.last_speech_time = now
            if self.speech_start_time is None and len(new_text.split()) > 0:
                self.speech_start_time = now
                if self.listening_start_time:
                    initial_speaking = min(now - self.listening_start_time, len(new_text.split()) * 0.38)
                    self.active_speaking_seconds = max(self.active_speaking_seconds, initial_speaking)
        if not self.realtime_mode and self.state == "listening" and len(self.target_stream_text) > 0 and self.dock_progress < 0.40:
            self.target_drawer_progress = 1.0
        self.darea.queue_draw()

    def set_pasted(self, seconds_left: int = 5, wpm: int = 0, delta: int = 0, avg_wpm: int = 0, word_count: int = 0, anim_idx: Optional[int] = None, is_typed: bool = False, is_note: bool = False):
        """Displays clean confirmation and countdown timer docked on the taskbar with settled WPM telemetry."""
        self.state = "pasted"
        self.is_typed = bool(is_typed)
        if is_note:
            self.is_note_mode = True
        self.seconds_left = int(seconds_left)
        self.progress = 1.0
        self.smooth_progress = 1.0
        self.pasted_time = time.time()
        if not self.has_splashed:
            self.spawn_droplets()
        self.target_drawer_progress = 0.0      # Retract drawer
        self.target_top_drawer_progress = 0.0  # Retract top mic pill
        self.target_dock_progress = 1.0        # Remain docked on top of taskbar
        if hasattr(self, "dimmer"):
            self.dimmer.set_active(False, instant=True)
        if wpm > 0:
            self.wpm = int(wpm)
            self.frozen_wpm = int(wpm)
            self.smooth_wpm = float(wpm)
        elif self.wpm == 0:
            self.wpm = self._calc_wpm()
        self.wpm_delta = int(delta)
        self.avg_wpm = int(avg_wpm)
        if word_count > 0:
            self.word_count = int(word_count)
            self.display_word_count = int(word_count)
        if anim_idx is not None:
            self.anim_index = int(anim_idx) % get_theme_count()
        self.darea.queue_draw()

    def set_listening_counts(self, word_count: int, char_count: int):
        now = time.time()
        if self.listening_start_time is None:
            self.listening_start_time = now
        if word_count > 0 and self.speech_start_time is None:
            self.speech_start_time = now
            if self.listening_start_time:
                initial_speaking = min(now - self.listening_start_time, word_count * 0.38)
                self.active_speaking_seconds = max(self.active_speaking_seconds, initial_speaking)
        if word_count != self.word_count or char_count != self.char_count:
            self.last_speech_time = now
        if self.state in ("connecting", "connecting_finish"):
            self.progress = 1.0
            self.state = "connecting_finish"
        else:
            self.state = "listening"
            self.set_status_message("Listening")
            if hasattr(self, "dimmer") and self.dimmer.enabled:
                self.dimmer.target_alpha = 0.0
        self.target_dock_progress = 0.0
        self.target_top_drawer_progress = 1.0
        self.word_count = word_count
        self.char_count = char_count
        self.darea.queue_draw()

    def set_counts(self, word_count: int, char_count: int):
        if self.state != "transcribing":
            self.display_word_count = 0
        self.state = "transcribing"
        self.word_count = word_count
        self.char_count = char_count
        self.target_top_drawer_progress = 0.0
        self.branding_phase = "idle"
        self.branding_label = ""
        self.branding_target_time = None
        if getattr(self, "recoil_start_time", None) is None:
            import random
            if random.random() < 0.65:
                self.recoil_start_time = time.time()
        if self.realtime_mode or len(self.target_stream_text) == 0:
            self.target_drawer_progress = 0.0
        # If frozen_wpm was already set at transcription start, preserve it;
        # otherwise finalize from active speaking time
        if self.frozen_wpm is None:
            if self.active_speaking_seconds > 0.8 and word_count > 0:
                eff_sec = max(self.active_speaking_seconds, 1.2)
                self.smooth_wpm = word_count / (eff_sec / 60.0)
                self.frozen_wpm = int(round(self.smooth_wpm))
            elif self.smooth_wpm > 0:
                self.frozen_wpm = int(round(self.smooth_wpm))
        self.darea.queue_draw()

    def _on_sigusr1(self, signum, frame):
        GLib.idle_add(self.set_transcribing)

    def _on_sigterm(self, signum, frame):
        GLib.idle_add(self.close)

    def _branding_telemetry_path(self) -> str:
        return os.path.join(os.path.expanduser("~/.config/antigravity_voice"), "telemetry.json")

    def _schedule_branding_for_session(self, increment: bool = True):
        """Persists branding cooldown across HUD spawns so occasional morphs actually trigger."""
        import json, random
        path = self._branding_telemetry_path()
        data = {}
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
        except Exception:
            pass
        cnt = int(data.get("branding_since_last", 0))
        cooldown = int(data.get("branding_cooldown", 5))
        if increment:
            cnt += 1
            data["branding_since_last"] = cnt
            data["branding_cooldown"] = cooldown
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception:
                pass
        self.sessions_since_last_branding = cnt
        self.branding_cooldown = cooldown
        self.branding_triggered_this_session = False
        self.branding_target_time = None
        if cnt >= cooldown and random.random() < 0.35:
            self.branding_target_time = random.uniform(7.5, 13.0)

    def _reset_branding_counter(self):
        import json, random
        path = self._branding_telemetry_path()
        data = {}
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        data = loaded
        except Exception:
            pass
        data["branding_since_last"] = 0
        data["branding_cooldown"] = random.randint(6, 11)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass
        self.sessions_since_last_branding = 0
        self.branding_cooldown = data["branding_cooldown"]

    def set_init_telemetry(self, dur_s: float, avg_s: float):
        """Shows startup latency (1 decimal) and % delta vs rolling avg beside the Alt badge for 10s."""
        dur_s = max(0.0, float(dur_s))
        avg_s = max(0.05, float(avg_s))
        pct = int(round(((dur_s - avg_s) / avg_s) * 100.0))
        if abs(pct) <= 2:
            self.init_stats_label = f"{dur_s:.1f}s avg"
            self.init_stats_color = (0.25, 0.85, 1.0)
        elif pct < 0:
            self.init_stats_label = f"{dur_s:.1f}s {pct}%"
            self.init_stats_color = (0.20, 0.92, 0.55)
        else:
            self.init_stats_label = f"{dur_s:.1f}s +{pct}%"
            self.init_stats_color = (1.0, 0.68, 0.22)
        now_m = time.monotonic()
        self.init_stats_shown_at = now_m
        self.init_stats_until = now_m + 10.0
        self.darea.queue_draw()

    def start_shatter_close(self):
        """Triggers a clearly visible Thanos-snap particle dissolve with audio cue, then exits."""
        if getattr(self, "_shatter_active", False):
            return
        if hasattr(self, "_mic_monitor"):
            self._mic_monitor.stop()
        # Non-blocking subtle close chime so user hears the shatter dissolve start
        try:
            sound_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sounds", "1_trigger_registered.wav")
            if os.path.exists(sound_path):
                player = "/usr/bin/paplay" if os.path.exists("/usr/bin/paplay") else "pw-play"
                subprocess.Popen([player, sound_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        theme_cfg = ELEMENT_THEMES.get(self.element_theme, ELEMENT_THEMES["water"])
        aura_rgb = theme_cfg.get("aura", (0.25, 0.85, 1.0))
        curr_drw_h = self.max_drawer_height * self.drawer_progress
        self._shatter_rect = (self.capsule_x, self.capsule_y, self.capsule_width, self.capsule_height + curr_drw_h)
        self._shatter_aura = aura_rgb
        self._shatter_particles = spawn_shatter_particles(
            self.capsule_x,
            self.capsule_y,
            self.capsule_width,
            self.capsule_height + curr_drw_h,
            aura_rgb=aura_rgb,
            count=260,
        )
        self._shatter_start = time.monotonic()
        self._shatter_active = True
        self.darea.queue_draw()

    def close(self):
        if hasattr(self, "_mic_monitor"):
            self._mic_monitor.stop()
        # Always guarantee microphone source is restored to unmuted on HUD close
        try:
            subprocess.run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "0"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        if hasattr(self, "_mouse_listener") and self._mouse_listener:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass
        if hasattr(self, "dimmer"):
            self.dimmer.close()
        if self.anim_timer:
            GLib.source_remove(self.anim_timer)
            self.anim_timer = None
        try:
            Gtk.main_quit()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass
        sys.exit(0)

    def _calc_wpm(self) -> int:
        if self.frozen_wpm is not None:
            return self.frozen_wpm
        if self.word_count <= 0 or self.speech_start_time is None:
            return 0
        if self.state in ("transcribing", "pasted") and self.smooth_wpm > 0:
            return int(round(self.smooth_wpm))

        effective_sec = max(self.active_speaking_seconds, 1.2)
        instant_wpm = self.word_count / (effective_sec / 60.0)

        # Adaptive stabilization formula:
        # High responsiveness on the first few words (alpha ~0.35)
        # Progressively higher inertia as dictation grows (alpha ~0.08 at 50 words)
        alpha = max(0.04, 1.0 / math.sqrt(max(self.word_count, 1) + 4.0))

        if self.smooth_wpm == 0.0:
            self.smooth_wpm = instant_wpm
        else:
            self.smooth_wpm = (alpha * instant_wpm) + ((1.0 - alpha) * self.smooth_wpm)

        return int(round(self.smooth_wpm))

    @staticmethod
    def _draw_morphed_capsule_path(cr, x, y, w, total_h, r):
        r = min(r, min(w, total_h) / 2.0)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.line_to(x + w, y + total_h - r)
        cr.arc(x + w - r, y + total_h - r, r, 0, math.pi / 2)
        cr.line_to(x + r, y + total_h)
        cr.arc(x + r, y + total_h - r, r, math.pi / 2, math.pi)
        cr.line_to(x, y + r)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    @staticmethod
    def _draw_pill_path(cr, x, y, w, h, r):
        r = min(r, min(w, h) / 2.0)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    _HUD_FONT_FAMILY = "Ubuntu, Lohit Devanagari, Lohit Gurmukhi, FreeSans"

    def _make_pango_layout(self, cr, text: str, px_size: float, bold: bool = False):
        """Creates a PangoCairo layout with Ubuntu + Devanagari (Hindi) + Gurmukhi (Punjabi) HarfBuzz shaping."""
        layout = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription()
        desc.set_family(self._HUD_FONT_FAMILY)
        desc.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
        desc.set_absolute_size(px_size * Pango.SCALE)
        layout.set_font_description(desc)
        layout.set_text(text, -1)
        return layout

    def on_draw(self, widget, cr):
        if not getattr(self, "first_paint_done", False):
            self.first_paint_done = True
            self.check_and_notify_ready()

        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        t = time.time() - self.t_start

        # Clear background (transparent)
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        # Thanos-snap shatter dissolve overlay when closing gracefully
        if getattr(self, "_shatter_active", False):
            elapsed = time.monotonic() - self._shatter_start
            draw_shatter_particles(
                cr,
                self._shatter_particles,
                elapsed,
                capsule_rect=getattr(self, "_shatter_rect", None),
                aura_rgb=getattr(self, "_shatter_aura", (0.25, 0.85, 1.0)),
            )
            return True

        capsule_x = self.capsule_x
        capsule_y = self.capsule_y
        capsule_w = self.capsule_width
        capsule_h = self.capsule_height
        mid_y = capsule_y + (capsule_h / 2.0)

        curr_drw_h = self.max_drawer_height * self.drawer_progress
        total_capsule_h = capsule_h + curr_drw_h
        r = capsule_h / 2.0  # 22px corner radius

        # Dynamic Top Pill Metrics
        # Dynamic Top Pill Metrics & Branding Phase Resolution
        b_phase = getattr(self, "branding_phase", "idle")
        if b_phase in ("show_powered", "show_created", "show_site"):
            disp_top_text = self.branding_label
            show_dot = self.branding_has_dot
            is_google_dot = (b_phase == "show_powered")
        else:
            disp_top_text = self.mic_name or "Microphone"
            show_dot = True
            is_google_dot = False

        curr_top_h = self.max_top_height * self.top_drawer_progress
        pill_seam_y = capsule_y + 3.0
        pill_top_y = pill_seam_y - curr_top_h
        top_radius = 10.0

        cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.5)
        m_ext = cr.text_extents(disp_top_text)

        pad_h = 14.0
        dot_dia = 6.0
        dot_gap = 8.0
        if show_dot:
            calc_w = math.ceil(pad_h + dot_dia + dot_gap + m_ext.width + pad_h)
        else:
            calc_w = math.ceil(pad_h + m_ext.width + pad_h)
        top_pill_w = max(110.0, min(calc_w, 350.0))
        top_pill_x = capsule_x + (capsule_w - top_pill_w) / 2.0
        if self.top_drawer_progress > 0.05 and curr_top_h > 1.0:
            self._last_top_pill_rect = (
                int(round(top_pill_x)),
                int(round(pill_top_y)),
                int(round(top_pill_w)),
                int(round(curr_top_h)),
            )
        else:
            self._last_top_pill_rect = None

        # =============================================================
        # -1. Ambient Breathing Outline Aura Glow (Speech Focus on Dimmer)
        # =============================================================
        if self.enable_dimming and self.state in ("connecting", "listening", "transcribing", "retrying"):
            theme_cfg = ELEMENT_THEMES.get(self.element_theme, ELEMENT_THEMES["water"])
            aura_rgb = theme_cfg.get("aura", (0.15, 0.75, 1.0))
            aura_pulse = 0.55 + 0.45 * math.sin(t * 3.14)

            cr.save()
            # Multi-layer soft neon glow around main capsule squircle
            for glow_w, glow_a in [(14.0, 0.05), (8.0, 0.12), (4.0, 0.25), (1.5, 0.55)]:
                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.set_source_rgba(aura_rgb[0], aura_rgb[1], aura_rgb[2], glow_a * aura_pulse)
                cr.set_line_width(glow_w)
                cr.stroke()

            # Soft glow around top mic pill if visible
            if self.top_drawer_progress > 0.05:
                for glow_w, glow_a in [(12.0, 0.04), (6.0, 0.10), (3.0, 0.20), (1.2, 0.45)]:
                    cr.new_sub_path()
                    cr.move_to(top_pill_x, pill_seam_y)
                    cr.line_to(top_pill_x, pill_top_y + top_radius)
                    cr.arc(top_pill_x + top_radius, pill_top_y + top_radius, top_radius, math.pi, 3 * math.pi / 2)
                    cr.line_to(top_pill_x + top_pill_w - top_radius, pill_top_y)
                    cr.arc(top_pill_x + top_pill_w - top_radius, pill_top_y + top_radius, top_radius, -math.pi / 2, 0)
                    cr.line_to(top_pill_x + top_pill_w, pill_seam_y)
                    cr.close_path()
                    cr.set_source_rgba(aura_rgb[0], aura_rgb[1], aura_rgb[2], glow_a * aura_pulse * self.top_drawer_progress)
                    cr.set_line_width(glow_w)
                    cr.stroke()

            cr.restore()

        # =============================================================
        # 0. Draw Attached Top Pill (Apple Dynamic Island Micro-HUD)
        # =============================================================
        if self.top_drawer_progress > 0.01:
            cr.save()
            # Clip top pill to render strictly above capsule seam
            cr.rectangle(top_pill_x - 4, pill_top_y - 2, top_pill_w + 8, curr_top_h + 5)
            cr.clip()

            # Shape: continuous squircle top corners, flat bottom into capsule seam
            cr.new_sub_path()
            cr.move_to(top_pill_x, pill_seam_y)
            cr.line_to(top_pill_x, pill_top_y + top_radius)
            cr.arc(top_pill_x + top_radius, pill_top_y + top_radius, top_radius, math.pi, 3 * math.pi / 2)
            cr.line_to(top_pill_x + top_pill_w - top_radius, pill_top_y)
            cr.arc(top_pill_x + top_pill_w - top_radius, pill_top_y + top_radius, top_radius, -math.pi / 2, 0)
            cr.line_to(top_pill_x + top_pill_w, pill_seam_y)
            cr.close_path()

            # Apple Frosted Specular Glass Fill
            glass_fill = cairo.LinearGradient(top_pill_x, pill_top_y, top_pill_x, pill_seam_y)
            glass_fill.add_color_stop_rgba(0.0, 0.07, 0.09, 0.12, 0.96)
            glass_fill.add_color_stop_rgba(1.0, 0.03, 0.04, 0.06, 0.98)
            cr.set_source(glass_fill)
            cr.fill_preserve()

            # Apple Specular Hairline Stroke
            border_pat = cairo.LinearGradient(top_pill_x, pill_top_y, top_pill_x, pill_seam_y)
            border_pat.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.22 * self.top_drawer_progress)
            border_pat.add_color_stop_rgba(0.6, 1.0, 1.0, 1.0, 0.08 * self.top_drawer_progress)
            border_pat.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.02 * self.top_drawer_progress)
            cr.set_source(border_pat)
            cr.set_line_width(0.9)
            cr.stroke()

            # Draw Apple Breathing Dot + Active Mic / Mute Label
            if self.top_drawer_progress > 0.35:
                alpha = min(1.0, (self.top_drawer_progress - 0.35) / 0.50)
                dot_center_x = top_pill_x + pad_h + (dot_dia / 2.0)
                dot_center_y = pill_top_y + (self.max_top_height / 2.0)

                disp_label = disp_top_text
                text_col = (0.95, 0.98, 0.96, 0.96 * alpha)

                if show_dot:
                    # Smooth Physiological Respiratory Pulse (T = 2.22s)
                    omega_t = 2.83 * t
                    sin_t = math.sin(omega_t)
                    halo_r = 5.5 + 1.5 * sin_t
                    halo_alpha = (0.22 + 0.16 * sin_t) * alpha

                    if is_google_dot:
                        # Google quad-color cycling: Blue -> Red -> Yellow -> Green
                        g_colors = [
                            (0.26, 0.52, 0.96),  # Google Blue
                            (0.92, 0.26, 0.21),  # Google Red
                            (0.98, 0.74, 0.02),  # Google Yellow
                            (0.20, 0.66, 0.33),  # Google Green
                        ]
                        cycle_idx = (t * 1.5) % 4.0
                        idx0 = int(cycle_idx)
                        idx1 = (idx0 + 1) % 4
                        frac = cycle_idx - idx0
                        c0, c1 = g_colors[idx0], g_colors[idx1]
                        dot_r = c0[0] + (c1[0] - c0[0]) * frac
                        dot_g = c0[1] + (c1[1] - c0[1]) * frac
                        dot_b = c0[2] + (c1[2] - c0[2]) * frac
                    else:
                        dot_r, dot_g, dot_b = (1.0, 0.23, 0.19)  # Permanent crimson red

                    # Outer soft aura
                    cr.arc(dot_center_x, dot_center_y, halo_r, 0, 2 * math.pi)
                    cr.set_source_rgba(dot_r, dot_g, dot_b, halo_alpha)
                    cr.fill()

                    # Inner core dot (3.2px radius)
                    cr.arc(dot_center_x, dot_center_y, 3.2, 0, 2 * math.pi)
                    cr.set_source_rgba(dot_r, dot_g, dot_b, 0.98 * alpha)
                    cr.fill()

                    text_start_x = dot_center_x + (dot_dia / 2.0) + dot_gap
                    max_label_w = top_pill_w - (pad_h * 2) - dot_dia - dot_gap
                else:
                    text_start_x = top_pill_x + pad_h
                    max_label_w = top_pill_w - (pad_h * 2)

                # Exact original Cairo Ubuntu 11.5px Bold for ASCII; PangoCairo only for non-ASCII/Indic
                if disp_label.isascii():
                    cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                    cr.set_font_size(11.5)
                    while len(disp_label) > 4 and cr.text_extents(disp_label).width > max_label_w:
                        disp_label = disp_label[:-2] + "…"
                    m_ext_disp = cr.text_extents(disp_label)
                    cr.set_source_rgba(*text_col)
                    cr.move_to(text_start_x, dot_center_y - (m_ext_disp.y_bearing / 2.0))
                    cr.show_text(disp_label)
                else:
                    pill_layout = self._make_pango_layout(cr, disp_label, 11.5, bold=True)
                    while len(disp_label) > 4 and pill_layout.get_pixel_size()[0] > max_label_w:
                        disp_label = disp_label[:-2] + "…"
                        pill_layout.set_text(disp_label, -1)
                    _, pill_lh = pill_layout.get_pixel_size()
                    cr.set_source_rgba(*text_col)
                    cr.move_to(text_start_x, dot_center_y - (pill_lh / 2.0))
                    PangoCairo.show_layout(cr, pill_layout)

            cr.restore()

        # =============================================================
        # 1. Draw Apple Dynamic Island Main Capsule (Morphs smoothly)
        # =============================================================
        curr_drw_h = self.max_drawer_height * self.drawer_progress
        total_capsule_h = capsule_h + curr_drw_h
        r = capsule_h / 2.0  # 22px corner radius

        # Physical Elastic Recoil on Conclusion: 40px horizontal squeeze & rebound
        recoil_scale_x = 1.0
        recoil_scale_y = 1.0
        if getattr(self, "recoil_start_time", None):
            recoil_elapsed = time.time() - self.recoil_start_time
            if recoil_elapsed < 0.45:
                damp = math.exp(-recoil_elapsed * 8.5)
                osc = math.sin(recoil_elapsed * 24.0)
                recoil_scale_x = 1.0 - (0.12 * damp * osc)
                recoil_scale_y = 1.0 + (0.06 * damp * osc)
            else:
                self.recoil_start_time = None

        has_recoil = (recoil_scale_x != 1.0 or recoil_scale_y != 1.0)
        if has_recoil:
            cr.save()
            cx = capsule_x + (capsule_w / 2.0)
            cy = capsule_y + (total_capsule_h / 2.0)
            cr.translate(cx, cy)
            cr.scale(recoil_scale_x, recoil_scale_y)
            cr.translate(-cx, -cy)

        # Physical Destruction Transformation of the HUD
        is_destructing = (self.state in ("connecting", "connecting_finish", "transcribing", "pasted") and self.progress_visible and self.smooth_progress > 0.005)
        hud_fade_alpha = 1.0

        if is_destructing:
            cr.save()
            cx = capsule_x + (capsule_w / 2.0)
            cy = capsule_y + (total_capsule_h / 2.0)
            prog = self.smooth_progress

            if self.element_theme == "air":
                # Air: gentle aerodynamic lift and subtle tilt
                cur_ang = (self.air_angle * 0.20) * prog
                cur_dy = math.sin(t * 8.0) * 1.5 * prog
                cr.translate(cx, cy + cur_dy)
                cr.rotate(cur_ang)
                cr.translate(-cx, -cy)

            elif self.element_theme == "lightning":
                # Lightning: subtle electric shock tremors on strikes
                strike_period = 0.36
                if (t % strike_period) < 0.12:
                    vib_x = math.sin(t * 80.0) * 1.5 * prog
                    vib_y = math.cos(t * 90.0) * 1.0 * prog
                    cr.translate(vib_x, vib_y)

            elif self.element_theme == "fire":
                # Fire: subtle convective heat shimmer
                vib_x = math.sin(t * 30.0) * 1.0 * prog
                cr.translate(vib_x, 0)

            elif self.element_theme == "water":
                # Water: gentle buoyant oscillation
                float_y = math.sin(t * 4.0) * 2.5 * prog
                cr.translate(0, float_y)

            elif self.element_theme == "cosmos":
                # Cosmos: subtle celestial orbital pulse
                pulse = 1.0 + math.sin(t * 2.5) * 0.003 * prog
                cr.translate(cx, cy)
                cr.scale(pulse, pulse)
                cr.translate(-cx, -cy)

            elif self.element_theme == "flora":
                # Flora: gentle organic breathing pulse
                pulse_y = 1.0 + math.sin(t * 2.8) * 0.015 * prog
                cr.translate(cx, cy)
                cr.scale(1.0, pulse_y)
                cr.translate(-cx, -cy)

            elif self.element_theme == "supernova":
                # Supernova: subtle thermal expansion
                pulse = 1.0 + (prog * 0.003)
                cr.translate(cx, cy)
                cr.scale(pulse, pulse)
                cr.translate(-cx, -cy)

            elif self.element_theme == "ice":
                # Ice: crystalline thermal stabilization
                shudder = math.sin(t * 45.0) * 0.8 * prog if prog < 0.5 else 0.0
                cr.translate(shudder, 0)

            elif self.element_theme == "matrix":
                # Matrix: subtle 1.2px cyber scanline jitter
                jitter = (math.sin(t * 70.0) * 1.2) * prog
                cr.translate(jitter, 0)

            elif self.element_theme == "sandstorm":
                # Sandstorm: gentle horizontal wind buffeting
                wind_x = math.sin(t * 40.0) * 1.2 * prog
                cr.translate(wind_x, 0)

            elif self.element_theme == "singularity":
                # Singularity: subtle relativistic gravitational wave ripple
                ripple = 1.0 + math.sin(t * 5.0) * 0.003 * prog
                cr.translate(cx, cy)
                cr.scale(ripple, 1.0)
                cr.translate(-cx, -cy)

            elif self.element_theme == "rain":
                # Rain / Flood: gentle sinking downward & slight buoyant rocking as HUD drowns
                sink_dy = math.pow(prog, 1.4) * 4.0
                rock_ang = math.sin(t * 3.5) * 0.012 * prog
                refract_y = math.sin(t * 7.0) * 0.6 * prog
                cr.translate(cx, cy + sink_dy + refract_y)
                cr.rotate(rock_ang)
                cr.translate(-cx, -cy)

            elif self.element_theme == "aurora":
                # Polar Aurora: slow breathing vertical drift
                drift_y = math.sin(t * 2.4) * 1.4 * prog
                cr.translate(0, drift_y)

            elif self.element_theme == "prism":
                # Prism Spectrum: subtle crystalline micro-pulse
                pulse = 1.0 + math.sin(t * 3.8) * 0.004 * prog
                cr.translate(cx, cy)
                cr.scale(pulse, pulse)
                cr.translate(-cx, -cy)

            elif self.element_theme == "radar":
                # Sonar Pulse: crisp micro-heartbeat synced to sonar ring
                beat = max(0.0, math.sin(t * 3.6)) ** 6
                sc = 1.0 + beat * 0.008 * prog
                cr.translate(cx, cy)
                cr.scale(sc, sc)
                cr.translate(-cx, -cy)

        # Bubble-Pop Outer Elastic Shockwave Ring
        if self.bubble_pop > 0.01:
            cr.save()
            ring_expand = (1.0 - self.bubble_pop) * 16.0
            ring_alpha = self.bubble_pop * 0.70 * hud_fade_alpha
            rx = capsule_x - ring_expand
            ry = capsule_y - ring_expand
            rw = capsule_w + (ring_expand * 2)
            rh = total_capsule_h + (ring_expand * 2)
            rr = r + ring_expand
            self._draw_morphed_capsule_path(cr, rx, ry, rw, rh, rr)
            cr.set_source_rgba(0.19, 0.82, 0.35, ring_alpha)
            cr.set_line_width(2.0 * self.bubble_pop)
            cr.stroke()
            cr.restore()

        self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)

        # Obsidian Frosted Glass Fill
        glass_fill = cairo.LinearGradient(capsule_x, capsule_y, capsule_x, capsule_y + total_capsule_h)
        glass_fill.add_color_stop_rgba(0.0, 0.08, 0.10, 0.14, 0.96 * hud_fade_alpha)
        glass_fill.add_color_stop_rgba(1.0, 0.03, 0.04, 0.07, 0.98 * hud_fade_alpha)
        cr.set_source(glass_fill)
        cr.fill_preserve()

        # =============================================================
        # 1.5. Dynamic Elemental Transformation Animation (0.0 -> 1.0)
        # =============================================================
        if self.state in ("connecting", "connecting_finish", "transcribing", "pasted") and self.progress_visible and self.smooth_progress > 0.005:
            fill_fraction = min(1.0, max(0.0, self.smooth_progress))
            theme_cfg = ELEMENT_THEMES.get(self.element_theme, ELEMENT_THEMES["water"])

            if self.element_theme == "fire":
                # ---------------------------------------------------------
                # FIRE: Roaring flames burn OUTSIDE the HUD perimeter
                # Natural physics: intense fire erupts UPWARDS from the top rim,
                # with complementary licking flames along the sides and base.
                # ---------------------------------------------------------
                cr.save()
                flame_intensity = fill_fraction

                # 1. Scorching Molten Heat Halo around capsule squircle border
                for halo_w, halo_a in [(14.0, 0.12), (7.0, 0.25), (2.0, 0.55)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(1.0, 0.40, 0.05, halo_a * flame_intensity)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # ---------------------------------------------------------
                # 2A. TOP UPWARD RAGING INFERNO (High Intensity & Vertical Reach)
                # ---------------------------------------------------------
                top_base_y = capsule_y
                top_flame_reach = 42.0 * flame_intensity

                def _draw_capsule_top_flame_lance(cx, w, h, curl, pinch=0.16):
                    x_left = cx - w * 0.5
                    x_right = cx + w * 0.5
                    tip_x = cx + curl
                    tip_y = top_base_y - h  # Fire reaches UPWARDS
                    cr.move_to(x_left, top_base_y)
                    cr.curve_to(x_left + w * 0.1, top_base_y - h * 0.45,
                                tip_x - w * pinch, tip_y + h * 0.15,
                                tip_x, tip_y)
                    cr.curve_to(tip_x + w * pinch, tip_y + h * 0.15,
                                x_right - w * 0.1, top_base_y - h * 0.45,
                                x_right, top_base_y)
                    cr.close_path()

                # Top Tier 1: Outer Scarlet Raging Flame Lances (26 overlapping tongues)
                cr.new_sub_path()
                for pi in range(26):
                    seed = pi * 37.1
                    cx = capsule_x + 8.0 + ((pi * 21.7 + math.sin(seed + t * 7.5) * 10.0) % (capsule_w - 16.0))
                    pw = 25.0 * (0.8 + 0.45 * math.sin(seed * 1.6))
                    ph = top_flame_reach * (0.70 + 0.35 * math.sin(t * 16.0 + seed))
                    curl = math.sin(t * 18.0 + pi * 2.5) * 9.0
                    _draw_capsule_top_flame_lance(cx, pw, ph, curl, pinch=0.15)

                top_flame_grad = cairo.LinearGradient(capsule_x, top_base_y, capsule_x, top_base_y - top_flame_reach)
                top_flame_grad.add_color_stop_rgba(0.0, 1.0, 0.55, 0.12, 0.95 * flame_intensity)
                top_flame_grad.add_color_stop_rgba(0.5, 0.96, 0.22, 0.05, 0.82 * flame_intensity)
                top_flame_grad.add_color_stop_rgba(1.0, 0.40, 0.02, 0.01, 0.0)
                cr.set_source(top_flame_grad)
                cr.fill()

                # Top Tier 2: Middle Vibrant Amber & Gold Lances (30 energetic tongues)
                cr.new_sub_path()
                for pi in range(30):
                    seed = pi * 49.3 + 15.7
                    cx = capsule_x + 10.0 + ((pi * 17.3 + math.cos(seed + t * 9.0) * 8.0) % (capsule_w - 20.0))
                    pw = 19.0 * (0.75 + 0.4 * math.sin(seed * 1.9))
                    ph = top_flame_reach * 0.78 * (0.65 + 0.35 * math.sin(t * 19.0 + seed))
                    curl = math.cos(t * 21.0 + pi * 2.9) * 7.0
                    _draw_capsule_top_flame_lance(cx, pw, ph, curl, pinch=0.13)

                top_mid_grad = cairo.LinearGradient(capsule_x, top_base_y, capsule_x, top_base_y - (top_flame_reach * 0.78))
                top_mid_grad.add_color_stop_rgba(0.0, 1.0, 0.85, 0.28, 0.96 * flame_intensity)
                top_mid_grad.add_color_stop_rgba(0.6, 1.0, 0.50, 0.08, 0.80 * flame_intensity)
                top_mid_grad.add_color_stop_rgba(1.0, 0.80, 0.18, 0.02, 0.0)
                cr.set_source(top_mid_grad)
                cr.fill()

                # Top Tier 3: Inner White-Hot Radiant Core Needles (34 fast needle tongues)
                cr.new_sub_path()
                for pi in range(34):
                    seed = pi * 63.7 + 27.9
                    cx = capsule_x + 12.0 + ((pi * 14.9) % (capsule_w - 24.0))
                    pw = 13.0 * (0.65 + 0.45 * math.sin(seed * 2.4))
                    ph = top_flame_reach * 0.48 * (0.55 + 0.45 * math.sin(t * 25.0 + seed))
                    curl = math.sin(t * 27.0 + pi * 3.5) * 5.0
                    _draw_capsule_top_flame_lance(cx, pw, ph, curl, pinch=0.09)

                top_core_grad = cairo.LinearGradient(capsule_x, top_base_y, capsule_x, top_base_y - (top_flame_reach * 0.48))
                top_core_grad.add_color_stop_rgba(0.0, 1.0, 1.0, 0.92, 1.0 * flame_intensity)
                top_core_grad.add_color_stop_rgba(0.5, 1.0, 0.88, 0.30, 0.85 * flame_intensity)
                top_core_grad.add_color_stop_rgba(1.0, 0.95, 0.35, 0.06, 0.0)
                cr.set_source(top_core_grad)
                cr.fill()

                # Crackling ember sparks bursting UPWARD into the air above the capsule
                for bi in range(22):
                    b_seed = bi * 67.3
                    b_speed = 95.0 + (bi * 16.0)
                    b_y_rel = ((t * b_speed + b_seed) % 65.0)
                    b_x = capsule_x + 8.0 + ((bi * 61.0 + math.sin(t * 6.5 + bi) * 18.0) % (capsule_w - 16.0))
                    b_y = top_base_y + 4.0 - b_y_rel  # Flying UPWARDS into the air!
                    s_sz = 1.4 + (bi % 3) * 0.7
                    spark_alpha = max(0.0, 0.90 - (b_y_rel / 65.0)) * flame_intensity
                    cr.arc(b_x, b_y, s_sz, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 0.90, 0.35, spark_alpha)
                    cr.fill()

                # ---------------------------------------------------------
                # 2B. BOTTOM & SIDE COMPLEMENTARY FLAMES
                # ---------------------------------------------------------
                base_y = capsule_y + total_capsule_h
                flame_max_reach = 26.0 * flame_intensity

                def _draw_capsule_flame_lance(cx, w, h, curl, pinch=0.18):
                    x_left = cx - w * 0.5
                    x_right = cx + w * 0.5
                    tip_x = cx + curl
                    tip_y = base_y + h
                    cr.move_to(x_left, base_y)
                    cr.curve_to(x_left + w * 0.1, base_y + h * 0.45,
                                tip_x - w * pinch, tip_y - h * 0.15,
                                tip_x, tip_y)
                    cr.curve_to(tip_x + w * pinch, tip_y - h * 0.15,
                                x_right - w * 0.1, base_y + h * 0.45,
                                x_right, base_y)
                    cr.close_path()

                # Bottom Tier A: Outer Scarlet Flame Lances (18 tongues)
                cr.new_sub_path()
                for pi in range(18):
                    seed = pi * 31.7
                    cx = capsule_x + 12.0 + ((pi * 23.5 + math.sin(seed + t * 6.0) * 8.0) % (capsule_w - 24.0))
                    pw = 22.0 * (0.8 + 0.4 * math.sin(seed * 1.5))
                    ph = flame_max_reach * (0.65 + 0.35 * math.sin(t * 14.0 + seed))
                    curl = math.sin(t * 16.0 + pi * 2.3) * 7.0
                    _draw_capsule_flame_lance(cx, pw, ph, curl, pinch=0.16)

                flame_grad = cairo.LinearGradient(capsule_x, base_y, capsule_x, base_y + flame_max_reach)
                flame_grad.add_color_stop_rgba(0.0, 1.0, 0.50, 0.10, 0.85 * flame_intensity)
                flame_grad.add_color_stop_rgba(0.5, 0.95, 0.20, 0.05, 0.70 * flame_intensity)
                flame_grad.add_color_stop_rgba(1.0, 0.35, 0.02, 0.01, 0.0)
                cr.set_source(flame_grad)
                cr.fill()

                # Bottom Tier B: Middle Bright Amber Lances (20 tongues)
                cr.new_sub_path()
                for pi in range(20):
                    seed = pi * 47.3 + 11.2
                    cx = capsule_x + 14.0 + ((pi * 19.1 + math.cos(seed + t * 7.5) * 6.0) % (capsule_w - 28.0))
                    pw = 18.0 * (0.7 + 0.35 * math.sin(seed * 1.8))
                    ph = flame_max_reach * 0.70 * (0.60 + 0.40 * math.sin(t * 16.0 + seed))
                    curl = math.cos(t * 18.0 + pi * 2.7) * 5.0
                    _draw_capsule_flame_lance(cx, pw, ph, curl, pinch=0.14)

                mid_grad = cairo.LinearGradient(capsule_x, base_y, capsule_x, base_y + (flame_max_reach * 0.70))
                mid_grad.add_color_stop_rgba(0.0, 1.0, 0.80, 0.25, 0.90 * flame_intensity)
                mid_grad.add_color_stop_rgba(0.6, 1.0, 0.45, 0.06, 0.65 * flame_intensity)
                mid_grad.add_color_stop_rgba(1.0, 0.75, 0.15, 0.02, 0.0)
                cr.set_source(mid_grad)
                cr.fill()

                # Bottom Tier C: Inner White-Hot Needles (22 needles)
                cr.new_sub_path()
                for pi in range(22):
                    seed = pi * 59.1 + 23.4
                    cx = capsule_x + 16.0 + ((pi * 16.7) % (capsule_w - 32.0))
                    pw = 13.0 * (0.6 + 0.4 * math.sin(seed * 2.2))
                    ph = flame_max_reach * 0.40 * (0.50 + 0.50 * math.sin(t * 22.0 + seed))
                    curl = math.sin(t * 24.0 + pi * 3.3) * 3.5
                    _draw_capsule_flame_lance(cx, pw, ph, curl, pinch=0.10)

                core_grad = cairo.LinearGradient(capsule_x, base_y, capsule_x, base_y + (flame_max_reach * 0.40))
                core_grad.add_color_stop_rgba(0.0, 1.0, 1.0, 0.85, 0.95 * flame_intensity)
                core_grad.add_color_stop_rgba(0.5, 1.0, 0.85, 0.25, 0.70 * flame_intensity)
                core_grad.add_color_stop_rgba(1.0, 0.90, 0.30, 0.05, 0.0)
                cr.set_source(core_grad)
                cr.fill()

                # Side flame tongues licking around curved ends
                for side_x, dir_mult in [(capsule_x + 2, -1), (capsule_x + capsule_w - 2, 1)]:
                    for s_i in range(6):
                        s_y = capsule_y + 6.0 + (s_i * 6.0)
                        reach = min(7.5, (math.sin(t * 18.0 + s_i * 1.9) * 3.0 + 4.5) * flame_intensity)
                        tip_px = side_x + (dir_mult * reach)
                        tip_py = s_y + math.cos(t * 14.0 + s_i) * 3.5
                        cr.new_sub_path()
                        cr.move_to(side_x, s_y - 2.5)
                        cr.curve_to(side_x + (dir_mult * reach * 0.35), s_y - 1.5, tip_px, tip_py - 0.5, tip_px, tip_py)
                        cr.curve_to(tip_px, tip_py + 0.5, side_x + (dir_mult * reach * 0.35), s_y + 1.5, side_x, s_y + 2.5)
                        cr.close_path()
                        cr.set_source_rgba(1.0, 0.70, 0.20, 0.75 * flame_intensity)
                        cr.fill()

                cr.restore()

            elif self.element_theme == "supernova":
                # ---------------------------------------------------------
                # SUPERNOVA: Solar thermal heating, sagging molten stalactites & dripping lava
                # ---------------------------------------------------------
                cr.save()
                melt_intensity = fill_fraction
                base_y = capsule_y + total_capsule_h

                # 1. Incandescent Molten Heat Aura
                for halo_w, halo_a in [(12.0, 0.12), (6.0, 0.22), (2.0, 0.45)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(1.0, 0.45, 0.10, halo_a * melt_intensity)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # 2. Sagging Molten Lava Stalactite Drips hanging from capsule bottom edge
                num_drips = 9
                drip_step = (capsule_w - 40.0) / float(num_drips - 1)
                cr.new_sub_path()
                for di in range(num_drips):
                    dx = capsule_x + 20.0 + (di * drip_step)
                    drip_len = (math.sin(t * 8.0 + di * 2.1) * 6.0 + 14.0) * math.pow(melt_intensity, 1.4)
                    dw = 8.0 * (1.0 - (di % 2) * 0.2)
                    cr.move_to(dx - dw * 0.5, base_y)
                    cr.curve_to(dx - dw * 0.3, base_y + drip_len * 0.6,
                                dx - 1.5, base_y + drip_len,
                                dx, base_y + drip_len)
                    cr.curve_to(dx + 1.5, base_y + drip_len,
                                dx + dw * 0.3, base_y + drip_len * 0.6,
                                dx + dw * 0.5, base_y)
                    cr.close_path()

                lava_grad = cairo.LinearGradient(capsule_x, base_y, capsule_x, base_y + 24.0)
                lava_grad.add_color_stop_rgba(0.0, 1.0, 0.85, 0.30, 0.95 * melt_intensity)
                lava_grad.add_color_stop_rgba(0.7, 1.0, 0.45, 0.10, 0.80 * melt_intensity)
                lava_grad.add_color_stop_rgba(1.0, 0.80, 0.15, 0.02, 0.0)
                cr.set_source(lava_grad)
                cr.fill()

                # 3. Detached molten droplets dripping downward with gravitational acceleration
                for di in range(7):
                    drop_cycle = (t * 2.2 + di * 0.38) % 1.0
                    drop_x = capsule_x + 25.0 + (di * drip_step)
                    drop_y = base_y + math.pow(drop_cycle, 2.0) * 42.0
                    drop_r = 3.0 * (1.0 - drop_cycle * 0.45)
                    drop_a = max(0.0, (1.0 - drop_cycle)) * melt_intensity
                    cr.arc(drop_x, drop_y, drop_r, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 0.75, 0.20, drop_a)
                    cr.fill()

                # Thermonuclear core flare on final stages (strictly within capsule path)
                if fill_fraction > 0.80:
                    flare_a = (fill_fraction - 0.80) * 5.0 * 0.45
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(1.0, 0.95, 0.80, flare_a)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "ice":
                # ---------------------------------------------------------
                # ICE: Delicate crystalline frost rime & hanging icicles (text remains 100% readable)
                # ---------------------------------------------------------
                cr.save()
                frost_intensity = fill_fraction
                base_y = capsule_y + total_capsule_h

                # 1. Subtle frost rime halo around squircle border (leaves text center clear)
                for halo_w, halo_a in [(14.0, 0.12), (6.0, 0.25), (1.5, 0.45)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.75, 0.92, 1.0, halo_a * frost_intensity)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # 2. Sharp crystalline icicles hanging below bottom edge
                for ii in range(16):
                    ix = capsule_x + 14.0 + (ii * (capsule_w - 28.0) / 15.0)
                    i_h = (9.0 + math.sin(ii * 1.9) * 4.5) * frost_intensity
                    cr.move_to(ix - 3.2, base_y)
                    cr.line_to(ix, base_y + i_h)
                    cr.line_to(ix + 3.2, base_y)
                    cr.close_path()
                    cr.set_source_rgba(0.85, 0.96, 1.0, 0.75 * frost_intensity)
                    cr.fill()

                # 3. Fine hairline ice crystal fractures along border
                if fill_fraction > 0.30:
                    sh_prog = (fill_fraction - 0.30) / 0.70
                    for bi in range(12):
                        sh_x = capsule_x + 15.0 + (bi * (capsule_w - 30.0) / 11.0)
                        sh_y = base_y + 12.0 + ((t * 40.0 + bi * 20.0) % 35.0)
                        cr.arc(sh_x, sh_y, 1.4, 0, 2 * math.pi)
                        cr.set_source_rgba(0.90, 0.98, 1.0, 0.70 * sh_prog)
                        cr.fill()

                cr.restore()

            elif self.element_theme == "matrix":
                # ---------------------------------------------------------
                # MATRIX: Cyber phosphor perimeter accents & digital voxels (text remains 100% readable)
                # ---------------------------------------------------------
                cr.save()
                # 1. Subtle green/cyan perimeter border glow
                for halo_w, halo_a in [(12.0, 0.10), (5.0, 0.22), (1.2, 0.50)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.10, 0.95, 0.40, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # 2. Digital 4x4 Voxels floating off the bottom and sides
                base_y = capsule_y + total_capsule_h
                for vi in range(16):
                    v_seed = vi * 53.7
                    v_speed = 45.0 + (vi * 10.0)
                    vx = capsule_x + 10.0 + ((vi * 47.0 + math.sin(t * 8.0 + vi) * 12.0) % (capsule_w - 20.0))
                    vy = base_y + ((t * v_speed + v_seed) % 45.0)
                    cr.rectangle(vx, vy, 3.5, 3.5)
                    cr.set_source_rgba(0.20, 1.0, 0.55, 0.75 * fill_fraction)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "sandstorm":
                # ---------------------------------------------------------
                # SANDSTORM: Pitted weathered erosion & horizontal golden dune dispersion
                # ---------------------------------------------------------
                cr.save()
                for di in range(5):
                    y_lane = capsule_y + 4.0 + (di * 8.5)
                    speed = 220.0 + (di * 45.0)
                    start_x = capsule_x + 4.0
                    end_x = capsule_x + capsule_w - 4.0
                    cr.new_sub_path()
                    cr.move_to(start_x, y_lane)
                    step = 6.0
                    for xi in range(int((end_x - start_x) / step) + 1):
                        px = start_x + (xi * step)
                        py = y_lane + math.sin((px * 0.05) - (t * 18.0) + di) * 3.5
                        cr.line_to(px, py)
                    cr.set_source_rgba(0.95, 0.80, 0.45, (0.35 + di * 0.10) * fill_fraction)
                    cr.set_line_width(2.0)
                    cr.stroke()

                for bi in range(35):
                    s_speed = 240.0 + (bi * 25.0)
                    sx = capsule_x + 6.0 + ((t * s_speed + bi * 31.0) % (capsule_w - 12.0))
                    sy = capsule_y + 2.0 + ((bi * 17.3) % (total_capsule_h - 4.0))
                    cr.arc(sx, sy, 1.4, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 0.88, 0.50, 0.80 * fill_fraction)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "singularity":
                # ---------------------------------------------------------
                # SINGULARITY: Relativistic accretion halo & spacetime spaghettification
                # ---------------------------------------------------------
                cr.save()
                cx = capsule_x + (capsule_w / 2.0)
                cy = capsule_y + (total_capsule_h / 2.0)

                for halo_w, halo_a in [(12.0, 0.12), (6.0, 0.28), (1.8, 0.65)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.65, 0.25, 1.0, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                for arm in (0.0, math.pi):
                    cr.new_sub_path()
                    for step_i in range(30):
                        theta = arm + (step_i * 0.22) - (t * 8.0)
                        r_step = (total_capsule_h * 0.45) * (1.0 - (step_i / 30.0)) * fill_fraction
                        px = cx + math.cos(theta) * (r_step * 2.2)
                        py = cy + math.sin(theta) * r_step
                        if step_i == 0:
                            cr.move_to(px, py)
                        else:
                            cr.line_to(px, py)
                    cr.set_source_rgba(0.85, 0.55, 1.0, 0.75 * fill_fraction)
                    cr.set_line_width(2.2)
                    cr.stroke()

                if fill_fraction > 0.82:
                    shock_r = (fill_fraction - 0.82) * 5.5 * 18.0
                    cr.arc(cx, cy, shock_r, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, max(0.0, 0.90 - (fill_fraction - 0.82) * 4.0))
                    cr.set_line_width(2.0)
                    cr.stroke()

                cr.restore()

            elif self.element_theme == "air":
                # ---------------------------------------------------------
                # AIR: Supersonic aerodynamic slipstream sweeps across & outside HUD
                # ---------------------------------------------------------
                cr.save()
                sweep_w = (capsule_w + 60.0) * fill_fraction

                # Aerodynamic supersonic gale shock ribbons
                for j in range(4):
                    y_lane = capsule_y + 6.0 + (j * 9.0)
                    speed_mult = 34.0 + (j * 8.0)
                    freq = 0.05 + (j * 0.015)
                    amp = 3.5 + (j % 2) * 1.5

                    start_x = capsule_x + 4.0
                    end_x = capsule_x + capsule_w - 4.0
                    cr.new_sub_path()
                    cr.move_to(start_x, y_lane)
                    step = 5.0
                    num_pts = int((end_x - start_x) / step) + 1
                    for i in range(num_pts):
                        pt_x = start_x + (i * step)
                        pt_y = y_lane + math.sin((pt_x * freq) - (t * speed_mult) + (j * 1.6)) * amp
                        cr.line_to(pt_x, pt_y)
                    cr.set_source_rgba(0.85, 0.95, 1.0, (0.35 + j * 0.10) * fill_fraction)
                    cr.set_line_width(1.8)
                    cr.stroke()

                # High-velocity drifting vapor wisps
                for bi in range(8):
                    w_speed = 140.0 + (bi * 30.0)
                    w_x = capsule_x + 6.0 + ((t * w_speed + bi * 75.0) % (capsule_w - 12.0))
                    w_y = capsule_y + 4.0 + ((bi * 19.3) % (total_capsule_h - 8.0))
                    cr.arc(w_x, w_y, 2.0, 0, 2 * math.pi)
                    cr.set_source_rgba(0.95, 0.98, 1.0, 0.70 * fill_fraction)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "lightning":
                # ---------------------------------------------------------
                # LIGHTNING: Lightning strikes shatter HUD, fracturing glass with
                # electric arcs, spreading cracks and disintegrating into sparks
                # ---------------------------------------------------------
                cr.save()
                cx = capsule_x + (capsule_w / 2.0)
                cy = capsule_y + (total_capsule_h / 2.0)

                # 1. Spreading glass fracture crack network across the capsule
                cr.save()
                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()

                num_main_cracks = 12
                reach = min(1.0, fill_fraction * 1.35)
                for ci in range(num_main_cracks):
                    base_ang = (ci * (2.0 * math.pi / num_main_cracks)) + (math.sin(ci * 4.3) * 0.25)
                    max_len = (capsule_w * 0.55) * reach
                    cr.new_sub_path()
                    cr.move_to(cx, cy)
                    curr_x, curr_y = cx, cy
                    for step_i in range(5):
                        s_len = max_len / 5.0
                        s_ang = base_ang + (math.sin(ci * 13.0 + step_i * 7.7) * 0.45)
                        curr_x += math.cos(s_ang) * s_len
                        curr_y += math.sin(s_ang) * s_len
                        cr.line_to(curr_x, curr_y)

                        # Forked sub-crack
                        if step_i == 2 and reach > 0.4:
                            f_ang = s_ang + 0.6
                            cr.line_to(curr_x + math.cos(f_ang) * 18.0, curr_y + math.sin(f_ang) * 18.0)
                            cr.move_to(curr_x, curr_y)

                    # Sharp electric white fissure line
                    cr.set_source_rgba(0.95, 0.98, 1.0, 0.95 * hud_fade_alpha)
                    cr.set_line_width(1.6)
                    cr.stroke()
                cr.restore()

                # 2. Electric arcs dancing along the capsule squircle border
                for halo_w, halo_a in [(14.0, 0.15), (7.0, 0.35), (2.5, 0.85)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.65, 0.80, 1.0, halo_a * fill_fraction * hud_fade_alpha)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # Dynamic electric sparks bursting along the cracks
                for bi in range(12):
                    sp_ang = bi * 0.52 + (t * 8.0)
                    sp_r = (bi * 15.0) % (capsule_w * 0.45 * reach)
                    sp_x = cx + math.cos(sp_ang) * sp_r
                    sp_y = cy + math.sin(sp_ang) * (sp_r * 0.25)
                    cr.arc(sp_x, sp_y, 1.8, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, 0.95 * hud_fade_alpha)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "cosmos":
                # ---------------------------------------------------------
                # COSMOS: Gravitational vortex / singularity outside HUD
                # ---------------------------------------------------------
                cr.save()
                center_x = capsule_x + (capsule_w / 2.0)
                center_y = capsule_y + (total_capsule_h / 2.0)

                # Soft squircle celestial halos hugging capsule border
                for halo_w, halo_a, r_c, g_c, b_c in [
                    (12.0, 0.12, 0.45, 0.18, 0.85),
                    (6.0, 0.28, 0.75, 0.35, 1.0),
                    (1.6, 0.65, 0.90, 0.60, 1.0)
                ]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(r_c, g_c, b_c, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # Swirling Galaxy Spiral Stardust Streams contoured around the squircle perimeter
                for arm_offset in (0.0, math.pi):
                    cr.new_sub_path()
                    for step_i in range(32):
                        theta = arm_offset + (step_i * 0.20) + (t * 3.5)
                        stream_prog = step_i / 31.0
                        rx = (capsule_w * 0.46) + math.sin(step_i * 0.4) * 6.0
                        ry = (total_capsule_h * 0.46) + math.cos(step_i * 0.4) * 4.0
                        sp_x = center_x + math.cos(theta) * rx * stream_prog
                        sp_y = center_y + math.sin(theta) * ry * stream_prog
                        if step_i == 0:
                            cr.move_to(sp_x, sp_y)
                        else:
                            cr.line_to(sp_x, sp_y)
                    cr.set_source_rgba(0.85, 0.55, 1.0, 0.50 * fill_fraction)
                    cr.set_line_width(1.8)
                    cr.stroke()

                # Orbiting crystal stars hugging squircle border (strictly bounded within capsule margins)
                for bi in range(8):
                    st_theta = (t * (1.2 + bi * 0.3)) + (bi * 0.78)
                    st_rx = (capsule_w * 0.45) + (bi * 1.2)
                    st_ry = (total_capsule_h * 0.42) + (bi * 0.8)
                    st_x = center_x + math.cos(st_theta) * st_rx
                    st_y = center_y + math.sin(st_theta) * st_ry
                    cr.arc(st_x, st_y, 1.6, 0, 2 * math.pi)
                    cr.set_source_rgba(0.92, 0.85, 1.0, 0.85 * fill_fraction)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "flora":
                # ---------------------------------------------------------
                # FLORA: Bioluminescent vines & foliage creeping outside HUD
                # ---------------------------------------------------------
                cr.save()
                growth_w = capsule_w * fill_fraction
                flora_h = total_capsule_h * fill_fraction

                # Bioluminescent Vine Runners wrapping around squircle border
                for v_idx in range(2):
                    cr.new_sub_path()
                    y_anchor = capsule_y + total_capsule_h + 3.0 - (v_idx * 16.0)
                    step = 6.0
                    num_pts = int(growth_w / step) + 1
                    for i in range(num_pts):
                        pt_x = capsule_x + (i * step)
                        pt_y = y_anchor + math.sin((pt_x * 0.06) + (t * 2.5) + v_idx) * 4.5
                        if i == 0:
                            cr.move_to(pt_x, pt_y)
                        else:
                            cr.line_to(pt_x, pt_y)
                            if i % 6 == 0:
                                cr.arc(pt_x, pt_y - 3.0, 2.4, 0, 2 * math.pi)
                    cr.set_source_rgba(0.35, 1.0, 0.65, 0.75 * fill_fraction)
                    cr.set_line_width(1.6)
                    cr.stroke()

                # Floating glowing pollen spores outside HUD
                for bi in range(7):
                    p_speed = 30.0 + (bi * 8.0)
                    p_y_rel = ((t * p_speed + bi * 55.0) % 55.0)
                    p_x = capsule_x + 15.0 + ((bi * 68.0 + math.sin(t * 2.0 + bi) * 16.0) % (capsule_w - 30.0))
                    p_y = capsule_y + total_capsule_h + 10.0 - p_y_rel
                    cr.arc(p_x, p_y, 2.0, 0, 2 * math.pi)
                    cr.set_source_rgba(0.35, 1.0, 0.65, max(0.0, 0.80 - (p_y_rel / 55.0)) * fill_fraction)
                    cr.fill()

                cr.restore()

            elif self.element_theme == "rain":
                # ---------------------------------------------------------
                # RAIN: Torrential monsoon downpour floods & submerges the HUD
                # ---------------------------------------------------------
                cr.save()

                # 1. Subtle Monsoon Hydro Aura around capsule squircle border
                for halo_w, halo_a in [(12.0, 0.10), (6.0, 0.22), (1.8, 0.50)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.25, 0.65, 0.95, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                # 2. Slanted falling rain streaks within safe HUD margins
                for ri in range(18):
                    r_spd = 320.0 + (ri * 24.0)
                    rx = capsule_x + 10.0 + ((ri * 27.5 - t * 90.0) % (capsule_w - 20.0))
                    ry = capsule_y - 8.0 + ((ri * 33.1 + t * r_spd) % (total_capsule_h + 16.0))
                    d_len = 10.0 + (ri % 4) * 3.0
                    cr.move_to(rx, ry)
                    cr.line_to(rx - 2.5, ry + d_len)
                    cr.set_source_rgba(0.70, 0.90, 1.0, 0.50 * fill_fraction)
                    cr.set_line_width(1.2)
                    cr.stroke()

                # 3. Rain impact micro-splash ripples on capsule top rim
                for si in range(6):
                    sp_cycle = (t * 4.0 + si * 0.35) % 1.0
                    sp_x = capsule_x + 24.0 + (si * (capsule_w - 48.0) / 5.0)
                    sp_y = capsule_y + 1.0
                    cr.save()
                    cr.translate(sp_x, sp_y)
                    cr.scale(1.0, 0.40)
                    cr.arc(0, 0, sp_cycle * 4.2, 0, 2 * math.pi)
                    cr.set_source_rgba(0.85, 0.96, 1.0, (1.0 - sp_cycle) * 0.65 * fill_fraction)
                    cr.set_line_width(1.0)
                    cr.stroke()
                    cr.restore()

                # 4. Flooding water rising INSIDE capsule to submerge and drown it
                cr.save()
                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()

                water_baseline_y = capsule_y + total_capsule_h - (total_capsule_h * fill_fraction * 1.15)
                wave_amp = 3.6 * (1.0 - 0.45 * fill_fraction)
                if fill_fraction >= 0.96:
                    wave_amp *= 0.30

                cr.new_sub_path()
                cr.move_to(capsule_x, capsule_y + total_capsule_h)

                step = 5.0
                num_pts = int(capsule_w / step) + 1
                for i in range(num_pts):
                    pt_x = capsule_x + (i * step)
                    w1 = wave_amp * math.sin((pt_x * 0.042) + (t * 8.5))
                    w2 = (wave_amp * 0.40) * math.cos((pt_x * 0.088) - (t * 6.0))
                    pt_y = max(capsule_y - 2.0, min(capsule_y + total_capsule_h + 2.0, water_baseline_y + w1 + w2))
                    cr.line_to(pt_x, pt_y)

                cr.line_to(capsule_x + capsule_w, capsule_y + total_capsule_h)
                cr.close_path()

                flood_grad = cairo.LinearGradient(capsule_x, water_baseline_y - 6.0, capsule_x, capsule_y + total_capsule_h)
                flood_grad.add_color_stop_rgba(0.0, 0.28, 0.72, 0.98, 0.55 * fill_fraction)
                flood_grad.add_color_stop_rgba(0.5, 0.08, 0.38, 0.75, 0.75 * fill_fraction)
                flood_grad.add_color_stop_rgba(1.0, 0.01, 0.16, 0.45, 0.90 * fill_fraction)
                cr.set_source(flood_grad)
                cr.fill_preserve()

                # Luminous crest highlight foam line
                cr.set_source_rgba(0.80, 0.96, 1.0, 0.85 * fill_fraction)
                cr.set_line_width(1.4)
                cr.stroke()

                # Underwater bubbles rising from drowned capsule
                for bi in range(10):
                    b_speed = 38.0 + (bi * 8.0)
                    b_rel = ((t * b_speed + bi * 31.0) % max(10.0, total_capsule_h * fill_fraction))
                    bx = capsule_x + 22.0 + ((bi * 41.0 + math.sin(t * 3.0 + bi) * 12.0) % (capsule_w - 44.0))
                    by = capsule_y + total_capsule_h - b_rel
                    cr.arc(bx, by, 1.5 + (bi % 2) * 0.6, 0, 2 * math.pi)
                    cr.set_source_rgba(0.90, 0.98, 1.0, 0.65 * fill_fraction)
                    cr.fill()

                cr.restore()
                cr.restore()

            elif self.element_theme == "aurora":
                # ---------------------------------------------------------
                # AURORA: Polar geomagnetic ribbon curtains across capsule
                # ---------------------------------------------------------
                cr.save()
                for halo_w, halo_a in [(11.0, 0.09), (5.5, 0.22), (1.8, 0.52)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.20, 0.94, 0.74, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()
                step = 6.0
                num_pts = int(capsule_w / step) + 1
                ribbons = [
                    (0.32, 4.2, 2.8, 0.032, (0.16, 0.98, 0.68), (0.10, 0.55, 0.85)),
                    (0.55, 3.6, -2.2, 0.045, (0.38, 0.88, 1.0), (0.48, 0.22, 0.92)),
                    (0.72, 2.8, 3.4, 0.058, (0.62, 0.42, 1.0), (0.18, 0.95, 0.78)),
                ]
                for frac_y, amp, spd, freq, c1, c2 in ribbons:
                    base_y = capsule_y + total_capsule_h * frac_y
                    cr.new_sub_path()
                    cr.move_to(capsule_x, capsule_y + total_capsule_h)
                    for i in range(num_pts):
                        px = capsule_x + i * step
                        py = base_y + amp * math.sin(px * freq + t * spd) + (amp * 0.4) * math.cos(px * freq * 1.9 - t * spd * 0.7)
                        cr.line_to(px, py)
                    cr.line_to(capsule_x + capsule_w, capsule_y + total_capsule_h)
                    cr.close_path()
                    grad = cairo.LinearGradient(capsule_x, base_y - 8.0, capsule_x + capsule_w, capsule_y + total_capsule_h)
                    grad.add_color_stop_rgba(0.0, c1[0], c1[1], c1[2], 0.42 * fill_fraction)
                    grad.add_color_stop_rgba(0.6, c2[0], c2[1], c2[2], 0.34 * fill_fraction)
                    grad.add_color_stop_rgba(1.0, c1[0], c1[1], c1[2], 0.10 * fill_fraction)
                    cr.set_source(grad)
                    cr.fill()
                cr.restore()

            elif self.element_theme == "prism":
                # ---------------------------------------------------------
                # PRISM: Refracting iridescent spectrum bands sweeping HUD
                # ---------------------------------------------------------
                cr.save()
                hue_shift = (t * 0.45) % 1.0
                for halo_w, halo_a in [(10.0, 0.09), (5.0, 0.22), (1.8, 0.55)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    br = 0.55 + 0.45 * math.sin((hue_shift + 0.0) * 2 * math.pi)
                    bg = 0.55 + 0.45 * math.sin((hue_shift + 0.33) * 2 * math.pi)
                    bb = 0.55 + 0.45 * math.sin((hue_shift + 0.66) * 2 * math.pi)
                    cr.set_source_rgba(br, bg, bb, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()
                spec = cairo.LinearGradient(capsule_x, capsule_y, capsule_x + capsule_w, capsule_y + total_capsule_h)
                stops = [
                    (0.00, 1.0, 0.32, 0.58),
                    (0.25, 1.0, 0.78, 0.26),
                    (0.50, 0.32, 0.96, 0.72),
                    (0.75, 0.26, 0.68, 1.0),
                    (1.00, 0.76, 0.36, 1.0),
                ]
                for pos, sr, sg, sb in stops:
                    spec.add_color_stop_rgba((pos + hue_shift) % 1.0, sr, sg, sb, 0.34 * fill_fraction)
                cr.set_source(spec)
                cr.paint()

                # Diagonal refracted glass light sweep
                sweep_x = capsule_x - 60.0 + ((t * 170.0) % (capsule_w + 140.0))
                sw_grad = cairo.LinearGradient(sweep_x - 28.0, capsule_y, sweep_x + 28.0, capsule_y + total_capsule_h)
                sw_grad.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.0)
                sw_grad.add_color_stop_rgba(0.5, 1.0, 1.0, 1.0, 0.45 * fill_fraction)
                sw_grad.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
                cr.move_to(sweep_x - 36.0, capsule_y + total_capsule_h)
                cr.line_to(sweep_x - 8.0, capsule_y)
                cr.line_to(sweep_x + 26.0, capsule_y)
                cr.line_to(sweep_x - 2.0, capsule_y + total_capsule_h)
                cr.close_path()
                cr.set_source(sw_grad)
                cr.fill()
                cr.restore()

            elif self.element_theme == "radar":
                # ---------------------------------------------------------
                # RADAR: Concentric sonar pulse rings & rotating sweep beam
                # ---------------------------------------------------------
                cr.save()
                for halo_w, halo_a in [(10.0, 0.09), (5.0, 0.22), (1.8, 0.52)]:
                    self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                    cr.set_source_rgba(0.14, 0.92, 0.66, halo_a * fill_fraction)
                    cr.set_line_width(halo_w)
                    cr.stroke()

                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()
                rcx = capsule_x + capsule_w * 0.5
                rcy = capsule_y + total_capsule_h * 0.5
                max_rad = max(capsule_w, total_capsule_h) * 0.62

                # Expanding concentric sonar rings
                for ri in range(3):
                    phase = (t * 0.72 + ri / 3.0) % 1.0
                    rad = max(6.0, phase * max_rad)
                    alpha = (1.0 - phase) * 0.65 * fill_fraction
                    cr.arc(rcx, rcy, rad, 0.0, 2.0 * math.pi)
                    cr.set_source_rgba(0.24, 0.98, 0.72, alpha)
                    cr.set_line_width(1.6)
                    cr.stroke()

                # Rotating sweep wedge
                ang = (t * 2.6) % (2.0 * math.pi)
                cr.move_to(rcx, rcy)
                cr.arc(rcx, rcy, max_rad, ang - 0.55, ang)
                cr.close_path()
                cr.set_source_rgba(0.18, 0.96, 0.68, 0.20 * fill_fraction)
                cr.fill()
                cr.move_to(rcx, rcy)
                cr.line_to(rcx + math.cos(ang) * max_rad, rcy + math.sin(ang) * max_rad)
                cr.set_source_rgba(0.60, 1.0, 0.85, 0.75 * fill_fraction)
                cr.set_line_width(1.4)
                cr.stroke()
                cr.restore()

            else:
                # ---------------------------------------------------------
                # WATER (Default): Organic dual-harmonic liquid wave fill INSIDE capsule
                # ---------------------------------------------------------
                cr.save()
                self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
                cr.clip()

                water_baseline_y = capsule_y + total_capsule_h - (total_capsule_h * fill_fraction)
                wave_amp = 3.2 * (1.0 - 0.45 * fill_fraction)
                if fill_fraction >= 0.98:
                    wave_amp *= 0.35

                cr.new_sub_path()
                cr.move_to(capsule_x, capsule_y + total_capsule_h)

                step = 5.0
                num_pts = int(capsule_w / step) + 1
                for i in range(num_pts):
                    pt_x = capsule_x + (i * step)
                    w1 = wave_amp * math.sin((pt_x * 0.038) + (t * 7.5))
                    w2 = (wave_amp * 0.45) * math.sin((pt_x * 0.082) - (t * 5.2))
                    pt_y = max(capsule_y - 2.0, min(capsule_y + total_capsule_h + 2.0, water_baseline_y + w1 + w2))
                    cr.line_to(pt_x, pt_y)

                cr.line_to(capsule_x + capsule_w, capsule_y + total_capsule_h)
                cr.close_path()

                top_col = theme_cfg.get("top_color", (0.22, 0.74, 0.97, 0.44))
                bot_col = theme_cfg.get("bot_color", (0.01, 0.45, 0.80, 0.62))
                crest_col = theme_cfg.get("crest_glow", (0.65, 0.90, 1.0, 0.65))

                water_grad = cairo.LinearGradient(capsule_x, water_baseline_y - 6.0, capsule_x, capsule_y + total_capsule_h)
                water_grad.add_color_stop_rgba(0.0, top_col[0], top_col[1], top_col[2], top_col[3])
                water_grad.add_color_stop_rgba(1.0, bot_col[0], bot_col[1], bot_col[2], bot_col[3])
                cr.set_source(water_grad)
                cr.fill_preserve()

                # Luminous crest highlight foam line
                crest_pat = cairo.LinearGradient(capsule_x, water_baseline_y, capsule_x + capsule_w, water_baseline_y)
                crest_pat.add_color_stop_rgba(0.0, crest_col[0], crest_col[1], crest_col[2], 0.15)
                crest_pat.add_color_stop_rgba(0.5, crest_col[0], crest_col[1], crest_col[2], crest_col[3])
                crest_pat.add_color_stop_rgba(1.0, crest_col[0], crest_col[1], crest_col[2], 0.15)
                cr.set_source(crest_pat)
                cr.set_line_width(1.4)
                cr.stroke()

                # Ambient underwater micro-bubbles rising gently
                for bi in range(6):
                    b_seed = bi * 91.3
                    b_speed = 36.0 + (bi * 9.0)
                    b_y_rel = ((t * b_speed + b_seed) % max(12.0, total_capsule_h * fill_fraction))
                    b_x = capsule_x + 30.0 + ((bi * 85.0 + math.sin(t * 2.2 + bi) * 14.0) % (capsule_w - 60.0))
                    b_y = capsule_y + total_capsule_h - b_y_rel
                    if b_y > water_baseline_y + 4.0:
                        cr.arc(b_x, b_y, 1.5, 0, 2 * math.pi)
                        cr.set_source_rgba(1.0, 1.0, 1.0, 0.40)
                        cr.fill()

                cr.restore()

        # Apple Specular Hairline Stroke
        self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
        border_pat = cairo.LinearGradient(capsule_x, capsule_y, capsule_x, capsule_y + total_capsule_h)
        border_pat.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.22)
        border_pat.add_color_stop_rgba(0.4, 1.0, 1.0, 1.0, 0.08)
        border_pat.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.04)
        cr.set_source(border_pat)
        cr.set_line_width(0.9)
        cr.stroke()

        # Draw live typewriter stream text in lower morphing zone if expanded
        if self.drawer_progress > 0.30 and len(self.displayed_stream_text) > 0:
            text_alpha = min(1.0, (self.drawer_progress - 0.30) / 0.50)
            cr.save()
            # Clip strictly to lower interior
            cr.rectangle(capsule_x + 16, capsule_y + capsule_h, capsule_w - 32, curr_drw_h)
            cr.clip()

            # Fast-blinking CLI terminal cursor (5.5 Hz blink)
            cursor_visible = (int(time.time() * 5.5) % 2 == 0)
            max_text_w = capsule_w - 48.0
            stream_center_y = capsule_y + capsule_h + (curr_drw_h / 2.0)
            stream_y = stream_center_y + 3.0
            disp = self.displayed_stream_text

            now_m = time.monotonic()
            reveal_dt = now_m - getattr(self, "_last_char_reveal_ts", 0.0)
            reveal_k = getattr(self, "_newly_revealed_count", 0)
            fade_dur = 0.18

            if disp.isascii():
                # Ultra-smooth Cairo Ubuntu 12.0px: soft fade-in + subtle upward glide + damped scroll
                cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                cr.set_font_size(12.0)
                full_w = cr.text_extents(disp + " _").width
                target_scroll = max(0.0, full_w - max_text_w)
                self._stream_scroll_x += (target_scroll - getattr(self, "_stream_scroll_x", 0.0)) * 0.28
                if abs(target_scroll - self._stream_scroll_x) < 0.2:
                    self._stream_scroll_x = target_scroll

                display_str = disp
                draw_x = capsule_x + 22.0 - self._stream_scroll_x
                if reveal_k > 0 and reveal_dt < fade_dur and len(display_str) >= reveal_k:
                    u = max(0.0, min(1.0, reveal_dt / fade_dur))
                    ease_out = 1.0 - (1.0 - u) ** 3
                    prefix = display_str[:-reveal_k]
                    tail = display_str[-reveal_k:]
                    cr.set_source_rgba(0.88, 0.91, 0.97, 0.90 * text_alpha)
                    cr.move_to(draw_x, stream_y)
                    cr.show_text(prefix)
                    pref_adv = cr.text_extents(prefix).x_advance
                    cr.set_source_rgba(0.95, 0.97, 1.0, 0.92 * text_alpha * ease_out)
                    cr.move_to(draw_x + pref_adv, stream_y + (1.0 - ease_out) * 3.0)
                    cr.show_text(tail)
                    lw = pref_adv + cr.text_extents(tail).x_advance
                else:
                    cr.set_source_rgba(0.88, 0.91, 0.97, 0.90 * text_alpha)
                    cr.move_to(draw_x, stream_y)
                    cr.show_text(display_str)
                    lw = cr.text_extents(display_str).x_advance
                target_cursor_x = draw_x + lw + 2.0
                stream_layout = None
            else:
                # PangoCairo HarfBuzz shaping + Lohit Devanagari (Hindi) / Lohit Gurmukhi (Punjabi)
                stream_layout = self._make_pango_layout(cr, disp + " _", 12.0, bold=False)
                full_w = stream_layout.get_pixel_size()[0]
                target_scroll = max(0.0, full_w - max_text_w)
                self._stream_scroll_x += (target_scroll - getattr(self, "_stream_scroll_x", 0.0)) * 0.28
                if abs(target_scroll - self._stream_scroll_x) < 0.2:
                    self._stream_scroll_x = target_scroll
                display_str = disp
                stream_layout.set_text(display_str, -1)
                lw, lh = stream_layout.get_pixel_size()
                draw_x = capsule_x + 22.0 - self._stream_scroll_x
                cr.set_source_rgba(0.88, 0.91, 0.97, 0.90 * text_alpha)
                cr.move_to(draw_x, stream_center_y - (lh / 2.0))
                PangoCairo.show_layout(cr, stream_layout)
                target_cursor_x = draw_x + lw + 2.0

            # Soft left-edge fade mask when horizontally scrolled (Apple Music style dissolve)
            if self._stream_scroll_x > 2.0:
                fade_g = cairo.LinearGradient(capsule_x + 16.0, 0, capsule_x + 42.0, 0)
                fade_g.add_color_stop_rgba(0.0, 0.05, 0.06, 0.09, 0.96)
                fade_g.add_color_stop_rgba(1.0, 0.05, 0.06, 0.09, 0.0)
                cr.rectangle(capsule_x + 16.0, capsule_y + capsule_h, 26.0, curr_drw_h)
                cr.set_source(fade_g)
                cr.fill()

            # Smooth gliding cursor X interpolation
            if self._cursor_smooth_x is None or abs(target_cursor_x - self._cursor_smooth_x) > 80.0:
                self._cursor_smooth_x = target_cursor_x
            else:
                self._cursor_smooth_x += (target_cursor_x - self._cursor_smooth_x) * 0.45

            # Cursor Mode:
            # Active (speaking or actively typing): Solid box cursor (blinking CMD style block)
            # Waiting (user stopped speaking >= 0.5s and typing caught up): _ blinking underscore cursor
            now_time = time.time()
            time_since_speech = now_time - self.last_speech_time
            is_typing = (len(self.displayed_stream_text) < len(self.target_stream_text))
            is_speaking = (time_since_speech < 0.50)
            is_active_speech_or_type = (is_typing or is_speaking)

            if cursor_visible:
                cursor_x = self._cursor_smooth_x
                cr.set_source_rgba(0.22, 0.85, 1.0, 0.95 * text_alpha)

                if is_active_speech_or_type:
                    box_w = 7.0
                    box_h = 12.0
                    box_y = stream_y - 10.5
                    cr.rectangle(cursor_x, box_y, box_w, box_h)
                    cr.fill()
                elif stream_layout is None:
                    cr.move_to(cursor_x, stream_y)
                    cr.show_text("_")
                else:
                    stream_layout.set_text("_", -1)
                    _, ulh = stream_layout.get_pixel_size()
                    cr.move_to(cursor_x, stream_center_y - (ulh / 2.0))
                    PangoCairo.show_layout(cr, stream_layout)

            cr.restore()

        # 3. Draw live interactive Wispr Flow waveform (voice-reactive via MicLevelMonitor while listening)
        bars_start_x = capsule_x + 20
        mic_level = None
        if getattr(self, "is_mic_muted", False):
            is_stale = True
        elif self.state in ("connecting", "connecting_finish", "transcribing"):
            is_stale = False
        elif self.state == "listening":
            is_stale = False
            if hasattr(self, "_mic_monitor"):
                mic_level = self._mic_monitor.level
        else:
            is_stale = True

        # Draw waveform via theme engine
        draw_animated_waveform(cr, bars_start_x, mid_y, t, is_stale, self.anim_index, level=mic_level)

        # 4. Draw status text with exact native styling
        cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(14.0)
        text_x = bars_start_x + (5 * 3.5 + 4 * 3.5) + 16.0
        text_y = mid_y + 5.0

        if self.state == "listening":
            is_note = getattr(self, "is_note_mode", False)
            active_label = "Note Capture" if is_note else "Listening"
            if getattr(self, "is_mic_muted", False):
                # Standard hyphens matching the exact character length of the active status label
                label_str = "-" * len(active_label)
                cr.set_source_rgba(1.0, 0.45, 0.40, 0.98)  # Red flatline paused
            else:
                label_str = active_label
                cr.set_source_rgba(0.20, 0.92, 0.55, 0.98) # Vibrant green listening
            cr.move_to(text_x, text_y)
            cr.show_text(label_str)
            label_ext = cr.text_extents(label_str)
            curr_x = text_x + label_ext.x_advance

            if self.word_count > 0:
                # In note mode, display clean compact word count without WPM to prevent timer collision
                count_str = f"{self.word_count}w" if is_note else (f"{self.word_count}w   ({self._calc_wpm()} wpm)" if self._calc_wpm() > 0 else f"{self.word_count}w")
                sep_str = "   ·   "
                cr.set_source_rgba(0.55, 0.60, 0.70, 0.85)
                cr.move_to(curr_x, text_y)
                cr.show_text(sep_str)
                sep_ext = cr.text_extents(sep_str)
                curr_x += sep_ext.x_advance

                if is_stale:
                    cr.set_source_rgba(1.0, 0.68, 0.25, 0.98)
                else:
                    cr.set_source_rgba(0.20, 0.92, 0.55, 0.98)
                cr.move_to(curr_x, text_y)
                cr.show_text(count_str)
        elif self.state in ("connecting", "connecting_finish", "retrying", "error"):
            label_str = self.status_message if self.status_message else ("Connecting to voice engine..." if "connecting" in self.state else ("Retrying..." if self.state == "retrying" else "No Speech Detected"))
            is_conn = "connecting" in self.state
            if self.state == "error":
                col_r, col_g, col_b = (0.96, 0.68, 0.40)  # Warm Amber / Peach (premium macOS Dynamic Island style)
            elif is_conn:
                col_r, col_g, col_b = (0.96, 0.97, 0.99)
            else:
                col_r, col_g, col_b = (1.0, 0.75, 0.28)

            # Defensive bound: ensure status text never overlaps or touches badge
            max_label_w = capsule_w - (text_x - capsule_x) - 95.0
            def _fit_label(s: str) -> str:
                if not s:
                    return ""
                res = str(s)
                while len(res) > 8 and cr.text_extents(res).width > max_label_w:
                    res = res[:-1]
                return res

            label_str = _fit_label(label_str)
            prev_msg_str = _fit_label(self.previous_status_message) if self.previous_status_message else ""

            if self.message_transition_progress < 1.0 and prev_msg_str:
                p = self.message_transition_progress
                ease_p = 1.0 - math.pow(1.0 - p, 3.0)

                # Previous message sliding up and fading out
                cr.save()
                cr.set_source_rgba(col_r, col_g, col_b, (1.0 - ease_p) * 0.95)
                cr.move_to(text_x, text_y - (ease_p * 6.0))
                cr.show_text(prev_msg_str)
                cr.restore()

                # Current message sliding up from below and fading in
                cr.save()
                cr.set_source_rgba(col_r, col_g, col_b, ease_p * 0.95)
                cr.move_to(text_x, text_y + ((1.0 - ease_p) * 6.0))
                cr.show_text(label_str)
                cr.restore()
            else:
                cr.set_source_rgba(col_r, col_g, col_b, 0.95)
                cr.move_to(text_x, text_y)
                cr.show_text(label_str)
        elif self.state == "pasted":
            if getattr(self, "is_note_mode", False):
                label_str = "Note Saved"
                cr.set_source_rgba(0.75, 0.55, 1.0, 0.98)  # Obsidian Purple
                cr.move_to(text_x, text_y)
                cr.show_text(label_str)
            else:
                label_str = "Typed" if getattr(self, "is_typed", False) else "Pasted"
                cr.set_source_rgba(0.25, 0.90, 1.0, 0.98) if getattr(self, "is_typed", False) else cr.set_source_rgba(0.20, 0.92, 0.55, 0.98)
                cr.move_to(text_x, text_y)
                cr.show_text(label_str)
                label_ext = cr.text_extents(label_str)
                curr_x = text_x + label_ext.x_advance

                sep_str = "   ·   "
                cr.set_source_rgba(0.55, 0.60, 0.70, 0.85)
                cr.move_to(curr_x, text_y)
                cr.show_text(sep_str)
                sep_ext = cr.text_extents(sep_str)
                curr_x += sep_ext.x_advance

                # WPM displayed in Yellow
                wpm_val = self.wpm if self.wpm > 0 else self._calc_wpm()
                stat_str = f"{wpm_val} wpm" if wpm_val > 0 else "Ready"
                cr.set_source_rgba(1.0, 0.88, 0.20, 0.98)  # Bright Yellow
                cr.move_to(curr_x, text_y)
                cr.show_text(stat_str)
                stat_ext = cr.text_extents(stat_str)
                curr_x += stat_ext.x_advance

                # Telemetry Benchmark: Historical Average Comparison
                if wpm_val > 0 and self.avg_wpm > 0:
                    if self.wpm_delta > 0:
                        delta_str = f"  (+{self.wpm_delta} avg)"
                        cr.set_source_rgba(0.20, 0.92, 0.55, 0.98)  # Emerald Green
                    elif self.wpm_delta < 0:
                        delta_str = f"  ({self.wpm_delta} avg)"
                        cr.set_source_rgba(1.0, 0.32, 0.32, 0.98)  # Coral Red
                    else:
                        delta_str = "  (±0 avg)"
                        cr.set_source_rgba(0.65, 0.70, 0.80, 0.90)
                    cr.move_to(curr_x, text_y)
                    cr.show_text(delta_str)
        else:
            label_str = "Transcribing"
            cr.set_source_rgba(1.0, 0.78, 0.25, 0.98)  # Golden Amber Transcribing
            cr.move_to(text_x, text_y)
            cr.show_text(label_str)
            label_ext = cr.text_extents(label_str)
            curr_x = text_x + label_ext.x_advance

            if self.word_count > 0:
                sep_str = "   ·   "
                cr.set_source_rgba(0.55, 0.60, 0.70, 0.85)
                cr.move_to(curr_x, text_y)
                cr.show_text(sep_str)
                sep_ext = cr.text_extents(sep_str)
                curr_x += sep_ext.x_advance

                # Animated processed-word ramp (0 -> total, paced by the bar);
                # display_word_count is advanced in on_tick. Same style as the
                # listening count ("Nw", vibrant green) but slightly larger.
                shown_words = min(getattr(self, "display_word_count", 0), self.word_count)
                count_str = f"{shown_words}w"
                cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(16.0)
                cr.set_source_rgba(0.20, 0.92, 0.55, 0.98)  # Vibrant green, as in listening
                cr.move_to(curr_x, text_y)
                cr.show_text(count_str)
            else:
                dots_str = "..."
                cr.set_source_rgba(0.65, 0.70, 0.80, 0.85)
                cr.move_to(curr_x, text_y)
                cr.show_text(dots_str)

        # 5. Hotkey / Security Status pill badge on the right
        if self.state == "pasted":
            if getattr(self, "is_note_mode", False):
                badge_text = "NOTE"
                badge_bg = (0.50, 0.25, 0.85, 0.24)
                badge_border = (0.65, 0.40, 1.0, 0.65)
                badge_fg = (0.85, 0.70, 1.0, 0.98)
            elif getattr(self, "is_typed", False):
                badge_text = "TYPED"
                badge_bg = (0.15, 0.70, 0.95, 0.20)
                badge_border = (0.25, 0.85, 1.0, 0.55)
                badge_fg = (0.35, 0.92, 1.0, 0.98)
            else:
                badge_text = "PASTED"
                badge_bg = (0.19, 0.82, 0.35, 0.18)
                badge_border = (0.19, 0.82, 0.35, 0.45)
                badge_fg = (0.20, 0.92, 0.55, 0.98)
        elif self.state == "transcribing":
            badge_text = "⏎ LOCKED"
            badge_bg = (1.0, 0.23, 0.19, 0.18)
            badge_border = (1.0, 0.23, 0.19, 0.48)
            badge_fg = (1.0, 0.35, 0.35, 0.98)
        elif self.state == "error":
            badge_text = "RETRY"
            badge_bg = (0.96, 0.68, 0.40, 0.14)
            badge_border = (0.96, 0.68, 0.40, 0.35)
            badge_fg = (0.96, 0.75, 0.50, 0.95)
        else:
            if getattr(self, "is_mic_muted", False):
                badge_text = "MUTED"
                badge_bg = (1.0, 0.23, 0.19, 0.22)
                badge_border = (1.0, 0.35, 0.30, 0.70)
                badge_fg = (1.0, 0.45, 0.40, 0.98)
            elif getattr(self, "is_note_mode", False):
                badge_text = "NOTE"
                badge_bg = (0.50, 0.25, 0.85, 0.24)
                badge_border = (0.65, 0.40, 1.0, 0.65)
                badge_fg = (0.85, 0.70, 1.0, 0.98)
            else:
                badge_text = self.mode_key
                badge_bg = (1.0, 1.0, 1.0, 0.08)
                badge_border = (1.0, 1.0, 1.0, 0.14)
                badge_fg = (0.70, 0.75, 0.85, 0.90)

        cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.5)
        ext = cr.text_extents(badge_text)
        badge_pad_x = 8.0
        badge_w = ext.width + (badge_pad_x * 2)
        badge_h = 22.0
        badge_x = capsule_x + capsule_w - badge_w - 14.0
        badge_y = mid_y - (badge_h / 2.0)

        # Badge background
        cr.new_sub_path()
        br = 5.0
        cr.arc(badge_x + badge_w - br, badge_y + br, br, -math.pi / 2, 0)
        cr.arc(badge_x + badge_w - br, badge_y + badge_h - br, br, 0, math.pi / 2)
        cr.arc(badge_x + br, badge_y + badge_h - br, br, math.pi / 2, math.pi)
        cr.arc(badge_x + br, badge_y + br, br, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.set_source_rgba(*badge_bg)
        cr.fill_preserve()
        cr.set_source_rgba(*badge_border)
        cr.set_line_width(0.8)
        cr.stroke()

        # Badge text
        cr.set_source_rgba(*badge_fg)
        text_baseline_y = mid_y - (ext.y_bearing / 2.0)
        cr.move_to(badge_x + badge_pad_x, text_baseline_y)
        cr.show_text(badge_text)

        # 5b. Compact startup latency pill right beside the Alt badge (visible for 10s, fades smoothly)
        init_lbl = getattr(self, "init_stats_label", "")
        init_until = getattr(self, "init_stats_until", 0.0)
        if init_lbl and time.monotonic() < init_until:
            now_m = time.monotonic()
            fade_in = min(1.0, max(0.0, (now_m - getattr(self, "init_stats_shown_at", 0.0)) / 0.25))
            fade_out = min(1.0, max(0.0, (init_until - now_m) / 0.50))
            pill_alpha = min(fade_in, fade_out)
            if pill_alpha > 0.01:
                cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(10.5)
                s_ext = cr.text_extents(init_lbl)
                sp_pad = 8.0
                sp_w = s_ext.width + sp_pad * 2.0
                sp_h = 22.0
                sp_x = capsule_x + capsule_w + 8.0
                sp_y = mid_y - (sp_h / 2.0)
                sr, sg, sb = getattr(self, "init_stats_color", (0.20, 0.92, 0.55))
                cr.new_sub_path()
                spr = sp_h / 2.0
                cr.arc(sp_x + sp_w - spr, sp_y + spr, spr, -math.pi / 2, math.pi / 2)
                cr.arc(sp_x + spr, sp_y + spr, spr, math.pi / 2, 3 * math.pi / 2)
                cr.close_path()
                cr.set_source_rgba(0.06, 0.08, 0.12, 0.92 * pill_alpha)
                cr.fill_preserve()
                cr.set_source_rgba(sr, sg, sb, 0.55 * pill_alpha)
                cr.set_line_width(1.0)
                cr.stroke()
                cr.set_source_rgba(sr, sg, sb, 0.98 * pill_alpha)
                cr.move_to(sp_x + sp_pad, mid_y - (s_ext.y_bearing / 2.0))
                cr.show_text(init_lbl)

        # 6. Backward Countdown Timer to the left of the badge (monotonic clock latched on listening start)
        if self.state == "listening":
            try:
                from config import WATCHDOG_TIMEOUT_SECONDS
                max_sec = float(WATCHDOG_TIMEOUT_SECONDS)
            except Exception:
                max_sec = 200.0
            timer_origin = getattr(self, "listening_timer_start", None)
            if timer_origin is not None:
                elapsed = max(0.0, time.monotonic() - timer_origin)
            else:
                elapsed = max(0.0, time.time() - self.t_start)
            rem_sec = max(0, int(round(max_sec - elapsed)))
            mins = rem_sec // 60
            secs = rem_sec % 60
            timer_text = f"{mins}:{secs:02d}"

            cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(14.0)
            t_ext = cr.text_extents(timer_text)
            timer_x = badge_x - t_ext.width - 14.0
            timer_baseline_y = mid_y - (t_ext.y_bearing / 2.0)

            # Dynamic 7-stage color progression:
            if rem_sec > 170:
                cr.set_source_rgba(0.98, 0.98, 1.0, 0.95)   # Crisp White
            elif rem_sec > 140:
                cr.set_source_rgba(0.20, 0.92, 0.55, 0.95)   # Mint Green
            elif rem_sec > 110:
                cr.set_source_rgba(0.15, 0.85, 1.0, 0.95)    # Electric Cyan
            elif rem_sec > 80:
                cr.set_source_rgba(1.0, 0.92, 0.20, 0.95)    # Lemon Yellow
            elif rem_sec > 50:
                cr.set_source_rgba(1.0, 0.78, 0.22, 0.95)    # Warm Gold
            elif rem_sec > 25:
                cr.set_source_rgba(1.0, 0.55, 0.18, 0.95)    # Vivid Amber Orange
            else:
                cr.set_source_rgba(1.0, 0.30, 0.30, 0.98)    # Urgent Coral Red

            cr.move_to(timer_x, timer_baseline_y)
            cr.show_text(timer_text)

# Capsule mute pill removed (top pill is the dedicated mute toggle)
        elif self.state == "pasted" and self.seconds_left > 0:
            timer_text = f"0:{self.seconds_left:02d}"
            cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(14.0)
            t_ext = cr.text_extents(timer_text)
            timer_x = badge_x - t_ext.width - 14.0
            timer_baseline_y = mid_y - (t_ext.y_bearing / 2.0)
            if getattr(self, "is_typed", False):
                cr.set_source_rgba(0.25, 0.90, 1.0, 0.95)   # Neon Cyan
            else:
                cr.set_source_rgba(0.20, 0.92, 0.55, 0.95)  # Mint Green
            cr.move_to(timer_x, timer_baseline_y)
            cr.show_text(timer_text)
        elif self.state in ("connecting", "connecting_finish"):
            pct_val = int(round(self.smooth_progress * 100))
            pct_val = max(1, min(99 if self.state == "connecting" else 100, pct_val))
            pct_text = f"{pct_val}%"

            cr.select_font_face("Ubuntu", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(13.0)
            t_ext = cr.text_extents(pct_text)
            pct_x = badge_x - t_ext.width - 14.0
            pct_baseline_y = mid_y - (t_ext.y_bearing / 2.0)

            # High-tech glowing mint green progress percentage readout
            cr.set_source_rgba(0.20, 0.92, 0.65, 0.90)
            cr.move_to(pct_x, pct_baseline_y)
            cr.show_text(pct_text)

        # =============================================================
        # 7. Seamless Progress Bar (Merged into Squircle Bottom Contour)
        # =============================================================
        if self.progress_visible and (self.state in ("connecting", "connecting_finish", "transcribing", "pasted") or self.smooth_progress > 0.005):
            cr.save()
            # Strictly clip to the capsule's squircle path so the progress bar seamlessly
            # rounds into the capsule's exact 22px corner radius on both sides!
            self._draw_morphed_capsule_path(cr, capsule_x, capsule_y, capsule_w, total_capsule_h, r)
            cr.clip()

            bar_h = 4.5
            bar_y = capsule_y + total_capsule_h - bar_h

            # Subtle dark frosted track along the bottom contour
            cr.rectangle(capsule_x, bar_y, capsule_w, bar_h)
            cr.set_source_rgba(0.04, 0.05, 0.08, 0.85)
            cr.fill()

            # Hairline track border separator
            cr.move_to(capsule_x, bar_y)
            cr.line_to(capsule_x + capsule_w, bar_y)
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.12)
            cr.set_line_width(0.7)
            cr.stroke()

            # Real-Time Progress Fill (snaps to 100% full upon completion, zero gap)
            is_full = (self.smooth_progress >= 0.98 or self.state == "pasted" or self.progress >= 0.98)
            fill_fraction = 1.0 if is_full else min(1.0, max(0.0, self.smooth_progress))
            fill_w = capsule_w * fill_fraction

            if fill_w > 0.5:
                # If not completely full, give the leading edge a gentle rounded pill head
                if not is_full and fill_w < capsule_w - 2.0:
                    cr.new_sub_path()
                    head_r = bar_h / 2.0
                    cr.move_to(capsule_x, bar_y)
                    cr.line_to(capsule_x + fill_w - head_r, bar_y)
                    cr.arc(capsule_x + fill_w - head_r, bar_y + head_r, head_r, -math.pi / 2, math.pi / 2)
                    cr.line_to(capsule_x, bar_y + bar_h)
                    cr.close_path()
                else:
                    cr.rectangle(capsule_x, bar_y, fill_w, bar_h)

                # Vibrant Emerald Green / Elemental Gradient
                theme_cfg = ELEMENT_THEMES.get(self.element_theme, ELEMENT_THEMES["water"])
                p_col = theme_cfg.get("particle_color", (0.20, 0.92, 0.55))
                bar_grad = cairo.LinearGradient(capsule_x, bar_y, capsule_x + max(fill_w, 20.0), bar_y)
                bar_grad.add_color_stop_rgba(0.0, 0.20, 0.90, 0.55, 0.95)
                bar_grad.add_color_stop_rgba(1.0, p_col[0], p_col[1], p_col[2], 1.0)
                cr.set_source(bar_grad)
                cr.fill_preserve()

                # Specular hairline on the top edge of the fill
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.35)
                cr.set_line_width(0.6)
                cr.stroke()

                # Specular shine bead at the leading head of the loading bar (when in motion)
                if not is_full and fill_w < capsule_w - 4.0:
                    bead_x = capsule_x + fill_w - 2.0
                    bead_pat = cairo.RadialGradient(bead_x, bar_y + (bar_h / 2.0), 0.5, bead_x, bar_y + (bar_h / 2.0), 5.0)
                    bead_pat.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.95)
                    bead_pat.add_color_stop_rgba(1.0, p_col[0], p_col[1], p_col[2], 0.0)
                    cr.set_source(bead_pat)
                    cr.paint()

            cr.restore()

        # =============================================================
        # 8. Elemental Particle Burst System (Physics & Speculars)
        # =============================================================
        if self.droplets:
            for d in self.droplets:
                cr.save()
                alpha = max(0.0, min(1.0, d["alpha"]))
                col = d["col"]
                p_type = d.get("type", "droplet")
                px, py, pr = d["x"], d["y"], d["r"]

                if p_type == "spark":
                    # Diamond ember spark
                    cr.move_to(px, py - pr * 1.3)
                    cr.line_to(px + pr * 0.9, py)
                    cr.line_to(px, py + pr * 1.3)
                    cr.line_to(px - pr * 0.9, py)
                    cr.close_path()
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.95)
                    cr.fill()
                    # Center core white hot
                    cr.arc(px, py, pr * 0.35, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 0.85, alpha * 0.95)
                    cr.fill()
                elif p_type == "star":
                    # 4-point crystal star
                    cr.move_to(px, py - pr * 1.4)
                    cr.line_to(px + pr * 0.4, py - pr * 0.4)
                    cr.line_to(px + pr * 1.4, py)
                    cr.line_to(px + pr * 0.4, py + pr * 0.4)
                    cr.line_to(px, py + pr * 1.4)
                    cr.line_to(px - pr * 0.4, py + pr * 0.4)
                    cr.line_to(px - pr * 1.4, py)
                    cr.line_to(px - pr * 0.4, py - pr * 0.4)
                    cr.close_path()
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.90)
                    cr.fill()
                    cr.arc(px, py, pr * 0.4, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.95)
                    cr.fill()
                elif p_type == "spore":
                    # Soft glowing pollen spore
                    cr.arc(px, py, pr, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.85)
                    cr.fill()
                    cr.arc(px, py, pr * 1.5, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.25)
                    cr.fill()
                elif p_type == "wisp":
                    # Ethereal floating wisp
                    cr.arc(px, py, pr * 1.1, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.75)
                    cr.fill()
                    cr.arc(px - pr * 0.3, py - pr * 0.3, pr * 0.4, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.90)
                    cr.fill()
                elif p_type == "plasma":
                    # Incandescent molten lava/plasma droplet
                    cr.arc(px, py, pr * 1.2, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.95)
                    cr.fill()
                    cr.arc(px, py - pr * 0.2, pr * 0.5, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 0.95, 0.60, alpha * 0.98)
                    cr.fill()
                elif p_type == "crystal":
                    # Hexagonal ice crystal
                    cr.new_sub_path()
                    for pt_i in range(6):
                        ang = pt_i * (math.pi / 3.0)
                        cx_pt = px + math.cos(ang) * pr * 1.2
                        cy_pt = py + math.sin(ang) * pr * 1.2
                        if pt_i == 0:
                            cr.move_to(cx_pt, cy_pt)
                        else:
                            cr.line_to(cx_pt, cy_pt)
                    cr.close_path()
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.90)
                    cr.fill()
                    cr.arc(px, py, pr * 0.4, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.95)
                    cr.fill()
                elif p_type == "voxel":
                    # Square digital voxel block
                    v_sz = pr * 1.8
                    cr.rectangle(px - v_sz / 2.0, py - v_sz / 2.0, v_sz, v_sz)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.92)
                    cr.fill()
                elif p_type == "sand":
                    # Horizontal wind-streaked sand grain
                    cr.move_to(px - pr * 1.5, py)
                    cr.line_to(px + pr * 1.5, py)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.88)
                    cr.set_line_width(pr * 0.9)
                    cr.stroke()
                elif p_type == "quantum":
                    # Pulsing ultraviolet quantum halo ring
                    cr.arc(px, py, pr * 1.3, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.85)
                    cr.set_line_width(1.2)
                    cr.stroke()
                    cr.arc(px, py, pr * 0.35, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.95)
                    cr.fill()
                else:
                    # Pure crystalline water droplet
                    cr.arc(px, py, pr, 0, 2 * math.pi)
                    cr.set_source_rgba(col[0], col[1], col[2], alpha * 0.92)
                    cr.fill()
                    # Specular glint highlight on droplet
                    cr.arc(px - pr * 0.3, py - pr * 0.3, pr * 0.35, 0, 2 * math.pi)
                    cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.95)
                    cr.fill()

                cr.restore()


        if is_destructing:
            cr.restore()

        if has_recoil:
            cr.restore()

        return True

def listen_stdin(hud):
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if line.startswith("progress:"):
            parts = line.split(":", 2)
            try:
                val = float(parts[1])
                stg = parts[2] if len(parts) > 2 else ""
                GLib.idle_add(hud.set_progress, val, stg)
            except Exception:
                pass
        elif line.startswith("text:"):
            txt = line[5:]
            GLib.idle_add(hud.set_stream_text, txt)
        elif line.startswith("realtime:"):
            parts = line.split(":")
            val = bool(int(parts[1])) if len(parts) > 1 and parts[1].isdigit() else False
            GLib.idle_add(hud.set_realtime_mode, val)
        elif line.startswith("mic:"):
            m_name = line.split(":", 1)[1]
            GLib.idle_add(hud.set_mic_name, m_name)
        elif line.startswith("theme:"):
            t_name = line.split(":", 1)[1]
            GLib.idle_add(hud.set_element_theme, t_name)
        elif line.startswith("anim:"):
            try:
                a_idx = int(line.split(":", 1)[1].strip())
                GLib.idle_add(hud.set_anim_index, a_idx)
            except Exception:
                pass
        elif line.startswith("connecting:"):
            parts = line.split(":", 2)
            c_msg = parts[1] if len(parts) > 1 else "Connecting..."
            try:
                exp_sec = float(parts[2]) if len(parts) > 2 else 1.85
            except Exception:
                exp_sec = 1.85
            GLib.idle_add(hud.set_connecting, c_msg, exp_sec)
        elif line == "connecting":
            GLib.idle_add(hud.set_connecting, "Connecting...", 1.85)
        elif line.startswith("dimming:"):
            try:
                d_val = bool(int(line.split(":", 1)[1]))
                GLib.idle_add(hud.set_dimming, d_val)
            except Exception:
                pass
        elif line.startswith("dimmer_active:"):
            try:
                d_act = bool(int(line.split(":", 1)[1]))
                GLib.idle_add(hud.set_dimmer_active, d_act)
            except Exception:
                pass
        elif line.startswith("note_mode:"):
            try:
                n_val = bool(int(line.split(":", 1)[1].strip()))
                GLib.idle_add(hud.set_note_mode, n_val)
            except Exception:
                pass
        elif line == "toggle_mute":
            GLib.idle_add(hud.toggle_mic_mute)
        elif line.startswith("mute:"):
            try:
                m_val = bool(int(line.split(":", 1)[1].strip()))
                GLib.idle_add(hud._apply_mic_mute_state, m_val)
            except Exception:
                pass
        elif line.startswith("pasted:") or line.startswith("typed:"):
            is_typed = line.startswith("typed:")
            parts = line.split(":")
            sec = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5
            wpm = int(parts[2]) if len(parts) > 2 and parts[2].lstrip('-').isdigit() else 0
            delta = int(parts[3]) if len(parts) > 3 and parts[3].lstrip('-+').isdigit() else 0
            avg_wpm = int(parts[4]) if len(parts) > 4 and parts[4].lstrip('-').isdigit() else 0
            wc = int(parts[5]) if len(parts) > 5 and parts[5].lstrip('-').isdigit() else 0
            anim = int(parts[6]) if len(parts) > 6 and parts[6].lstrip('-').isdigit() else None
            is_note = False
            for p in parts[7:]:
                if p.strip() in ("note", "1"):
                    is_note = True
                    break
            GLib.idle_add(hud.set_pasted, sec, wpm, delta, avg_wpm, wc, anim, is_typed, is_note)
        elif line.startswith("live_counts:"):
            parts = line.split(":")
            if len(parts) >= 3:
                try:
                    w_cnt = int(parts[1])
                    c_cnt = int(parts[2])
                    GLib.idle_add(hud.set_listening_counts, w_cnt, c_cnt)
                except ValueError:
                    pass
        elif line.startswith("counts:"):
            parts = line.split(":")
            if len(parts) >= 3:
                try:
                    w_cnt = int(parts[1])
                    c_cnt = int(parts[2])
                    GLib.idle_add(hud.set_counts, w_cnt, c_cnt)
                except ValueError:
                    pass
        elif line.startswith("force_no_dim:"):
            val = line.split(":", 1)[1].strip().lower() in ("1", "true", "yes", "on")
            hud._force_no_dim = val
            if val:
                GLib.idle_add(hud.set_dimming, False)
        elif line.startswith("dim:"):
            val = line.split(":", 1)[1].strip().lower() in ("1", "true", "yes", "on")
            GLib.idle_add(hud.set_enable_dimming, val)
        elif line.startswith("dim_opacity:"):
            try:
                op_val = float(line.split(":", 1)[1].strip())
                if op_val > 1.0:
                    op_val = op_val / 100.0
                GLib.idle_add(hud.set_dimmer_opacity, op_val)
            except ValueError:
                pass
        elif line.startswith("start:"):
            m = line.split(":", 1)[1]
            GLib.idle_add(hud.start_session, m)
        elif line == "start" or line == "reset":
            GLib.idle_add(hud.start_session, "Alt")
        elif line.startswith("mode:"):
            m = line.split(":", 1)[1]
            GLib.idle_add(hud.set_mode, m)
        elif line.startswith("retry:"):
            msg = line.split(":", 1)[1]
            GLib.idle_add(hud.set_retrying, msg)
        elif line.startswith("error:"):
            msg = line.split(":", 1)[1]
            GLib.idle_add(hud.set_error, msg)
        elif line == "error":
            GLib.idle_add(hud.set_error, "No Speech Detected")
        elif line.startswith("transcribe:"):
            msg = line.split(":", 1)[1]
            GLib.idle_add(hud.set_transcribing, msg)
        elif line == "transcribe":
            GLib.idle_add(hud.set_transcribing)
        elif line.startswith("init_stats:"):
            parts = line.split(":")
            if len(parts) >= 3:
                try:
                    GLib.idle_add(hud.set_init_telemetry, float(parts[1]), float(parts[2]))
                except ValueError:
                    pass
        elif line == "shatter_close":
            GLib.idle_add(hud.start_shatter_close)
            break
        elif line == "close":
            GLib.idle_add(hud.close)
            break

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--no-dim"]
    force_no_dim = ("--no-dim" in sys.argv[1:])
    mode_arg = args[0] if args else "Alt"
    hud = WhisperFlowHud(mode_arg, force_no_dim=force_no_dim)
    t = threading.Thread(target=listen_stdin, args=(hud,), daemon=True)
    t.start()
    Gtk.main()
