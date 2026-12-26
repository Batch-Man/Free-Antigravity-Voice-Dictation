#!/usr/bin/env python3
"""
Antigravity Voice Dictation — macOS Sequoia & VisionOS Settings & Dashboard.
Designed strictly following Apple Human Interface Guidelines:
- Translucent dark obsidian glass with Cairo 16px corner clipping & hairline borders.
- Window traffic lights (Close, Minimize, Zoom).
- Apple Segmented Pill Controller (Settings / History / About) with smooth stack cross-fades.
- Inset Apple Settings group cards with iOS/macOS toggle switches & precision sliders.
- Raycast-style prompt history cards with 1-click 'Copy & Arm (10s)' countdown integration.
"""

import sys
import os
import time
import math
import subprocess
import threading
from typing import Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango
import cairo

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from config import (
    load_config,
    save_config,
    USER_CONFIG_DIR,
    PROJECT_ROOT,
    APP_VERSION
)
from prompt_history import PromptHistoryManager, format_word_scale

# Platform adapter for clipboard capture and restoration
try:
    from platforms import get_platform_adapter
    _adapter = get_platform_adapter()
except Exception:
    _adapter = None

# Audio feedback
SOUNDS_DIR = os.path.join(PROJECT_ROOT, "sounds")

def play_audio(sound_name: str):
    wav = os.path.join(SOUNDS_DIR, f"{sound_name}.wav")
    if os.path.exists(wav):
        try:
            subprocess.Popen(["aplay", "-q", wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

CSS_BASE = """
window,
.glass-surface {
    font-family: "Ubuntu", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 13px;
}

window.obsidian-window {
    background-color: transparent;
}

.glass-surface {
    border-radius: 18px;
}

/* Header Bar */
.header-bar {
    padding: 12px 18px;
    border-bottom: 1px solid @border_subtle@;
}

.app-header-title {
    font-size: 14px;
    font-weight: 700;
    color: @text_primary@;
}

/* macOS traffic lights */
.traffic-light {
    min-width: 12px;
    min-height: 12px;
    padding: 0;
    border-radius: 999px;
    border: none;
    box-shadow: none;
}
.traffic-close { background-color: #ff5f57; }
.traffic-close:hover { background-color: #ff3b30; }
.traffic-min { background-color: #febc2e; }
.traffic-min:hover { background-color: #e5a41e; }
.traffic-max { background-color: #28c840; }
.traffic-max:hover { background-color: #1fb234; }

/* Linux / Windows header controls */
.win-ctrl {
    min-width: 30px;
    min-height: 26px;
    padding: 0;
    border-radius: 7px;
    border: none;
    background-image: none;
    background-color: transparent;
    color: @text_muted@;
    font-size: 14px;
    font-weight: 600;
    box-shadow: none;
}
.win-ctrl label { color: @text_muted@; }
.win-ctrl:hover label { color: @text_primary@; }
.win-ctrl-close:hover label { color: #ffffff; }
.win-ctrl:hover {
    background-color: @ctrl_hover@;
    color: @text_primary@;
}
.win-ctrl-close:hover {
    background-color: #e11d48;
    color: #ffffff;
}

/* Segmented Tabs */
.segmented-control {
    padding: 3px;
    border-radius: 10px;
    background-color: @pill_bg@;
    border: 1px solid @pill_border@;
}

.segment-btn {
    padding: 6px 16px;
    border-radius: 8px;
    border: none;
    background-image: none;
    background-color: transparent;
    color: @text_muted@;
    font-size: 13px;
    font-weight: 500;
    box-shadow: none;
}
.segment-btn:hover {
    color: @text_primary@;
    background-color: @ctrl_hover@;
}
.segment-btn label { color: @text_muted@; }
.segment-btn:hover label { color: @text_primary@; }
.segment-btn.active label { color: @text_primary@; font-weight: 600; }
.segment-btn.active,
.segment-btn.active:hover,
.segment-btn.active:focus {
    background-image: none;
    background-color: @tab_active_bg@;
    color: @text_primary@;
    font-weight: 600;
}

/* Header Pills & Theme Toggle */
.badge-pill-header {
    padding: 4px 10px;
    border-radius: 999px;
    background-color: @pill_bg@;
    border: 1px solid @pill_border@;
    color: @text_muted@;
    font-size: 12px;
    font-weight: 600;
}

.btn-theme-toggle label { color: @text_primary@; }
.btn-theme-toggle {
    padding: 4px 10px;
    min-height: 26px;
    border-radius: 8px;
    border: 1px solid @pill_border@;
    background-image: none;
    background-color: @pill_bg@;
    color: @text_primary@;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}
.btn-theme-toggle:hover {
    background-color: @ctrl_hover@;
}

/* Section Headers */
.micro-header {
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: @section_fg@;
    margin-top: 8px;
    margin-bottom: 4px;
    margin-left: 4px;
}

/* Inset Grouped Cards */
.settings-group {
    background-color: @card_bg@;
    border: 1px solid @border_main@;
    border-radius: 14px;
    box-shadow: @card_shadow@;
}

.settings-row {
    min-height: 44px;
    padding: 10px 18px;
    border-bottom: 1px solid @border_subtle@;
}
.settings-row:last-child {
    border-bottom: none;
}

.setting-title {
    font-size: 14px;
    font-weight: 600;
    color: @text_primary@;
}

.setting-description {
    font-size: 13px;
    font-weight: 400;
    color: @text_muted@;
}

/* Switches */
switch {
    min-width: 44px;
    min-height: 24px;
    border-radius: 999px;
    background-image: none;
    background-color: @switch_off@;
    border: 1px solid @pill_border@;
    color: transparent;
    font-size: 0px;
    transition: background-color 160ms ease;
}
switch:checked {
    background-image: none;
    background-color: @accent@;
    border-color: @accent@;
}
switch slider {
    min-width: 18px;
    min-height: 18px;
    margin: 2px;
    border-radius: 999px;
    background-color: #ffffff;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25);
}

/* Scales */
scale trough {
    min-height: 5px;
    min-width: 148px;
    border-radius: 999px;
    background-color: @switch_off@;
}
scale highlight {
    border-radius: 999px;
    background-color: @accent@;
}
scale slider {
    min-width: 16px;
    min-height: 16px;
    border-radius: 999px;
    background-color: #ffffff;
    border: 1px solid @border_main@;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.28);
}

.scale-val-label {
    min-width: 68px;
    font-family: "Ubuntu Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    color: @accent@;
}

/* History & About Cards */
.history-card {
    background-color: @card_bg@;
    border: 1px solid @border_main@;
    border-radius: 14px;
    padding: 16px 20px;
    box-shadow: @card_shadow@;
}

.about-hero-title {
    font-size: 22px;
    font-weight: 700;
    color: @accent@;
}

.about-hero-sub {
    font-size: 14px;
    font-weight: 400;
    color: @text_muted@;
}

.about-item-title {
    font-size: 14px;
    font-weight: 600;
    color: @text_primary@;
}

.about-item-desc {
    font-size: 13px;
    font-weight: 400;
    color: @text_muted@;
}

.keycap-badge {
    min-width: 210px;
    padding: 5px 10px;
    border-radius: 8px;
    background-color: @pill_bg@;
    border: 1px solid @pill_border@;
    font-family: "Ubuntu Mono", monospace;
    font-size: 12px;
    font-weight: 600;
    color: @pill_fg@;
}

.shortcut-name {
    font-size: 14px;
    font-weight: 600;
    color: @text_primary@;
}

.shortcut-desc {
    font-size: 13px;
    font-weight: 400;
    color: @text_muted@;
}

.badge-timestamp,
.badge-words {
    padding: 3px 9px;
    border-radius: 999px;
    background-color: @pill_bg@;
    border: 1px solid @pill_border@;
    color: @pill_fg@;
    font-size: 12px;
    font-weight: 600;
}

.badge-wpm {
    padding: 3px 9px;
    border-radius: 999px;
    background-color: @ok_bg@;
    border: 1px solid @ok_fg@;
    color: @ok_fg@;
    font-size: 12px;
    font-weight: 600;
}

.prompt-text-box {
    background-color: @inset_bg@;
    border: 1px solid @border_subtle@;
    border-radius: 10px;
    padding: 12px 14px;
}

.prompt-text {
    font-size: 13.5px;
    font-weight: 400;
    color: @text_primary@;
}

.empty-history-lbl {
    font-size: 13.5px;
    color: @text_muted@;
}

/* Search & Buttons */
.search-entry {
    min-height: 34px;
    padding: 4px 12px;
    border-radius: 9px;
    background-color: @inset_bg@;
    border: 1px solid @border_main@;
    color: @text_primary@;
    font-size: 13px;
}
.search-entry:focus {
    border-color: @accent@;
}

.btn-arm-action {
    padding: 6px 14px;
    border-radius: 8px;
    border: none;
    background-image: linear-gradient(180deg, #0071e3, #005bb5);
    color: #ffffff;
    font-size: 12.5px;
    font-weight: 600;
    box-shadow: none;
}
.btn-arm-action:hover {
    background-image: linear-gradient(180deg, #0a84ff, #0066cc);
}

.btn-secondary {
    padding: 6px 14px;
    border-radius: 8px;
    border: 1px solid @pill_border@;
    background-image: none;
    background-color: @pill_bg@;
    color: @text_primary@;
    font-size: 12.5px;
    font-weight: 500;
    box-shadow: none;
}
.btn-secondary:hover {
    background-color: @ctrl_hover@;
}

.save-status-ok {
    font-size: 12.5px;
    font-weight: 600;
    color: @ok_fg@;
}

.save-status-err {
    font-size: 12.5px;
    font-weight: 600;
    color: #ef4444;
}

.meta-footer-lbl {
    font-size: 12px;
    font-weight: 500;
    color: @text_muted@;
}


/* Stats Scorecard Tab */
.kpi-card {
    background-color: @card_bg@;
    border: 1px solid @border_main@;
    border-radius: 14px;
    padding: 12px 16px;
    box-shadow: @card_shadow@;
}
.kpi-card-highlight {
    background-color: @ok_bg@;
    border: 1px solid @ok_border@;
    border-radius: 14px;
    padding: 12px 16px;
    box-shadow: @card_shadow@;
}
.kpi-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: @section_fg@;
}
.kpi-value {
    font-size: 28px;
    font-weight: 700;
    color: @text_primary@;
}
.kpi-value-accent {
    font-size: 28px;
    font-weight: 700;
    color: @accent@;
}
.kpi-value-ok {
    font-size: 28px;
    font-weight: 700;
    color: @ok_fg@;
}
.kpi-sub {
    font-size: 12px;
    font-weight: 500;
    color: @text_muted@;
}
.pace-label {
    min-width: 155px;
    font-size: 13px;
    font-weight: 600;
    color: @text_primary@;
}
.pace-label-muted {
    min-width: 155px;
    font-size: 13px;
    font-weight: 500;
    color: @text_muted@;
}
.pace-val {
    min-width: 78px;
    font-family: "Ubuntu Mono", monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: @text_primary@;
}
.pace-bar-track {
    min-height: 10px;
    border-radius: 999px;
    background-color: @switch_off@;
}
.pace-bar-muted {
    min-height: 10px;
    border-radius: 999px;
    background-color: @text_muted@;
}
.pace-bar-accent {
    min-height: 10px;
    border-radius: 999px;
    background-color: @accent@;
}
.pace-bar-ok {
    min-height: 10px;
    border-radius: 999px;
    background-color: @ok_fg@;
}
.ach-card {
    background-color: @card_bg@;
    border: 1px solid @border_main@;
    border-radius: 12px;
    padding: 10px 14px;
}
.ach-card-unlocked {
    background-color: @ok_bg@;
    border: 1px solid @ok_border@;
    border-radius: 12px;
    padding: 10px 14px;
}
.ach-title {
    font-size: 13.5px;
    font-weight: 700;
    color: @text_primary@;
}
.ach-title-locked {
    font-size: 13.5px;
    font-weight: 600;
    color: @text_muted@;
}
.ach-badge-ok {
    padding: 2px 9px;
    border-radius: 999px;
    background-color: @ok_bg@;
    border: 1px solid @ok_border@;
    color: @ok_fg@;
    font-size: 11px;
    font-weight: 700;
}
.ach-badge-locked {
    padding: 2px 8px;
    border-radius: 999px;
    background-color: @pill_bg@;
    border: 1px solid @pill_border@;
    color: @text_muted@;
    font-size: 11px;
    font-weight: 600;
}
.cost-entry {
    min-width: 68px;
    min-height: 36px;
    padding: 4px 10px;
    border-radius: 9px;
    background-color: @inset_bg@;
    border: 1px solid @border_main@;
    font-family: "Ubuntu Mono", monospace;
    font-size: 14px;
    font-weight: 700;
    color: @text_primary@;
}
.cost-entry:focus {
    border-color: @accent@;
}
.savings-highlight {
    font-size: 13px;
    font-weight: 600;
    color: @ok_fg@;
}

/* Scrollbar */
scrollbar slider {
    min-width: 6px;
    border-radius: 999px;
    background-color: @pill_border@;
}
scrollbar trough {
    background-color: transparent;
}
"""

TOKENS_DARK = {
    "text_primary": "#f5f7fc",
    "text_muted": "#a8b6cc",
    "section_fg": "#cbd5e1",
    "accent": "#38bdf8",
    "ok_fg": "#33eb8c",
    "ok_bg": "rgba(51, 235, 140, 0.10)",
    "ok_border": "rgba(51, 235, 140, 0.38)",
    "card_bg": "rgba(255, 255, 255, 0.07)",
    "inset_bg": "rgba(0, 0, 0, 0.34)",
    "border_main": "rgba(255, 255, 255, 0.18)",
    "border_subtle": "rgba(255, 255, 255, 0.11)",
    "pill_bg": "rgba(255, 255, 255, 0.10)",
    "pill_border": "rgba(255, 255, 255, 0.18)",
    "pill_fg": "#d6e0f0",
    "ctrl_hover": "rgba(255, 255, 255, 0.13)",
    "tab_active_bg": "#2c3648",
    "switch_off": "rgba(255, 255, 255, 0.22)",
    "card_shadow": "0 2px 10px rgba(0, 0, 0, 0.30)",
}

TOKENS_LIGHT = {
    "text_primary": "#0f172a",
    "text_muted": "#475569",
    "section_fg": "#334155",
    "accent": "#0369a1",
    "ok_fg": "#047857",
    "ok_bg": "rgba(4, 120, 87, 0.08)",
    "ok_border": "rgba(4, 120, 87, 0.32)",
    "card_bg": "rgba(255, 255, 255, 0.94)",
    "inset_bg": "rgba(15, 23, 42, 0.04)",
    "border_main": "rgba(15, 23, 42, 0.11)",
    "border_subtle": "rgba(15, 23, 42, 0.07)",
    "pill_bg": "rgba(15, 23, 42, 0.06)",
    "pill_border": "rgba(15, 23, 42, 0.13)",
    "pill_fg": "#334155",
    "ctrl_hover": "rgba(15, 23, 42, 0.08)",
    "tab_active_bg": "#ffffff",
    "switch_off": "rgba(15, 23, 42, 0.14)",
    "card_shadow": "0 1px 4px rgba(15, 23, 42, 0.06)",
}


def _build_css(mode: str) -> str:
    tokens = TOKENS_LIGHT if mode == "light" else TOKENS_DARK
    css = CSS_BASE
    for k, v in tokens.items():
        css = css.replace(f"@{k}@", v)
    return css


def format_duration_smart(minutes: float) -> str:
    """Formats duration using smart units: min -> hrs -> days -> wks -> mos -> yrs."""
    m = max(0.0, float(minutes))
    if m == 0:
        return "0 min"
    if m < 1.0:
        return "<1 min"
    if m < 60.0:
        return f"{int(round(m))} min"
    hrs = m / 60.0
    if hrs < 24.0:
        return f"{hrs:.1f} hrs"
    days = hrs / 24.0
    if days < 7.0:
        return f"{days:.1f} days"
    wks = days / 7.0
    if wks < 4.345:
        return f"{wks:.1f} wks"
    mos = days / 30.4375
    if mos < 12.0:
        return f"{mos:.1f} mos"
    yrs = days / 365.25
    return f"{yrs:.1f} yrs"


def _get_service_status_label() -> str:
    if sys.platform.startswith("linux"):
        try:
            res = subprocess.run(
                ["systemctl", "--user", "is-active", "antigravity_voice.service"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1.5, check=False
            )
            state = res.stdout.decode("utf-8", errors="ignore").strip() or "inactive"
            return f"Service: {state}"
        except Exception:
            return "Service: unknown"
    return "Background service"


class SettingsAndAboutWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)

        self.set_title("Antigravity Voice · Preferences & Dashboard")
        self.set_default_size(840, 680)
        self.set_size_request(720, 540)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        self.set_decorated(False)
        self.set_app_paintable(True)

        self.config_data = load_config()
        self.theme_mode = self.config_data.get("theme_mode", "dark")
        self.history_mgr = PromptHistoryManager()
        self.css_provider = None
        self._scale_debounce_id = None
        self._save_clear_timer_id = None

        # Arming state tracking
        self._hud_subproc: Optional[subprocess.Popen] = None
        self._hud_countdown_stop = threading.Event()
        self._active_button_cleanup = None

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.connect("draw", self._on_draw_glass_backdrop)
        self.connect("button-press-event", self._on_window_drag_press)
        self.connect("destroy", self._on_window_destroy)

        self._load_css()
        self._build_layout()

    def _on_window_destroy(self, widget):
        self._hud_countdown_stop.set()
        if self._hud_subproc and self._hud_subproc.poll() is None:
            try:
                self._hud_subproc.terminate()
            except Exception:
                pass

    def _load_css(self):
        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._apply_theme()

    def _apply_theme(self):
        css = _build_css(self.theme_mode)
        if self.css_provider:
            self.css_provider.load_from_data(css.encode("utf-8"))
        self._update_theme_button_ui()
        if hasattr(self, "lbl_app_title"):
            self.lbl_app_title.set_text("Antigravity Voice")
            self.right_pill.set_text(APP_VERSION)
        if hasattr(self, "segmented_ctrl"):
            self.segmented_ctrl.queue_draw()
        self.queue_draw()

    def _update_theme_button_ui(self):
        if not hasattr(self, "lbl_theme_icon"):
            return
        if self.theme_mode == "light":
            self.btn_theme.set_tooltip_text("Switch to Dark Mode")
            self.lbl_theme_icon.set_text("🌙")
        else:
            self.btn_theme.set_tooltip_text("Switch to Light Mode")
            self.lbl_theme_icon.set_text("☀️")

    def _on_toggle_theme(self, widget):
        self.theme_mode = "light" if self.theme_mode == "dark" else "dark"
        self._apply_theme()
        if hasattr(self, "cards_box"):
            self._refresh_history_cards()
        self._trigger_auto_save()

    def _on_draw_glass_backdrop(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        radius = 18.0

        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        cr.new_sub_path()
        cr.arc(w - radius, radius, radius, -1.5707963, 0)
        cr.arc(w - radius, h - radius, radius, 0, 1.5707963)
        cr.arc(radius, h - radius, radius, 1.5707963, 3.1415926)
        cr.arc(radius, radius, radius, 3.1415926, 4.7123889)
        cr.close_path()

        # macOS Obsidian/Silver Glass Gradient Fill
        pat = cairo.LinearGradient(0, 0, 0, h)
        if self.theme_mode == "light":
            pat.add_color_stop_rgba(0.0, 0.97, 0.98, 0.99, 0.96)
            pat.add_color_stop_rgba(1.0, 0.92, 0.94, 0.96, 0.98)
            cr.set_source(pat)
            cr.fill_preserve()
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.08)
        else:
            pat.add_color_stop_rgba(0.0, 0.08, 0.10, 0.14, 0.96)
            pat.add_color_stop_rgba(1.0, 0.04, 0.05, 0.07, 0.98)
            cr.set_source(pat)
            cr.fill_preserve()
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.08)
        cr.set_line_width(1.0)
        cr.stroke()
        return False

    def _on_window_drag_press(self, widget, event):
        hh = self.header_bar.get_allocated_height() if hasattr(self, 'header_bar') else 54
        if event.button == 1 and event.y < hh:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def _build_layout(self):
        self.root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.root_box.get_style_context().add_class("glass-surface")
        self.add(self.root_box)

        # 1. Custom macOS Header Bar: Traffic Lights + App Title + Segmented Pill + Theme Button
        header_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.header_bar = header_bar
        header_bar.get_style_context().add_class("header-bar")
        self.root_box.pack_start(header_bar, False, False, 0)

        # Native OS window controls: top-left traffic lights on macOS; top-right buttons on Linux/Windows
        is_macos = (sys.platform == "darwin")
        if is_macos:
            ctrl_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ctrl_box.set_valign(Gtk.Align.CENTER)
            header_bar.pack_start(ctrl_box, False, False, 0)
            for cls, cb in [
                ("traffic-close", lambda w: self.destroy()),
                ("traffic-min", lambda w: self.iconify()),
                ("traffic-max", None)
            ]:
                b = Gtk.Button()
                b.set_size_request(12, 12)
                b.set_valign(Gtk.Align.CENTER)
                b.set_halign(Gtk.Align.CENTER)
                b.get_style_context().add_class("traffic-light")
                b.get_style_context().add_class(cls)
                if cb:
                    b.connect("clicked", cb)
                ctrl_box.pack_start(b, False, False, 0)
        else:
            ctrl_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            ctrl_box.set_valign(Gtk.Align.CENTER)
            header_bar.pack_end(ctrl_box, False, False, 0)
            for sym, is_close, cb in [
                ("−", False, lambda w: self.iconify()),
                ("□", False, lambda w: self.unmaximize() if self.is_maximized() else self.maximize()),
                ("×", True, lambda w: self.destroy()),
            ]:
                b = Gtk.Button(label=sym)
                b.get_style_context().add_class("win-ctrl")
                if is_close:
                    b.get_style_context().add_class("win-ctrl-close")
                b.connect("clicked", cb)
                ctrl_box.pack_start(b, False, False, 0)

        # App Title
        self.lbl_app_title = Gtk.Label()
        self.lbl_app_title.get_style_context().add_class('app-header-title')
        self.lbl_app_title.set_valign(Gtk.Align.CENTER)
        header_bar.pack_start(self.lbl_app_title, False, False, 6)

        # Centered Segmented Control
        header_bar.pack_start(Gtk.Box(), True, True, 0)  # Left flex spacer

        self.segmented_ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.segmented_ctrl.get_style_context().add_class("segmented-control")
        self.segmented_ctrl.set_valign(Gtk.Align.CENTER)
        header_bar.pack_start(self.segmented_ctrl, False, False, 0)

        header_bar.pack_start(Gtk.Box(), True, True, 0)  # Right flex spacer

        # Right status badge to balance titlebar
        self.right_pill = Gtk.Label()
        self.right_pill.get_style_context().add_class("badge-pill-header")
        self.right_pill.set_valign(Gtk.Align.CENTER)
        header_bar.pack_end(self.right_pill, False, False, 0)

        # Sun / Moon Theme Toggle Button
        self.btn_theme = Gtk.Button()
        self.btn_theme.get_style_context().add_class("btn-theme-toggle")
        self.btn_theme.set_valign(Gtk.Align.CENTER)
        self.btn_theme.set_focus_on_click(False)
        self.lbl_theme_icon = Gtk.Label()
        self.btn_theme.add(self.lbl_theme_icon)
        self.btn_theme.connect("clicked", self._on_toggle_theme)
        header_bar.pack_end(self.btn_theme, False, False, 4)

        self.tab_buttons = []
        tabs = [("⚙️ Settings", 0), ("📜 Prompts", 1), ("📊 Stats", 2), ("ℹ️ About", 3)]
        for label, idx in tabs:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("segment-btn")
            if idx == 0:
                btn.get_style_context().add_class("active")
            btn.set_focus_on_click(False)
            btn.connect("clicked", self._on_segment_tab_clicked, idx)
            self.segmented_ctrl.pack_start(btn, False, False, 0)
            self.tab_buttons.append(btn)

        # 2. Main Stack Container
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.stack.set_transition_duration(180)
        self.root_box.pack_start(self.stack, True, True, 0)

        self.page_settings = self._build_settings_page()
        self.page_history = self._build_history_page()
        self.page_stats = self._build_stats_page()
        self.page_about = self._build_about_page()

        self.stack.add_named(self.page_settings, "settings")
        self.stack.add_named(self.page_history, "history")
        self.stack.add_named(self.page_stats, "stats")
        self.stack.add_named(self.page_about, "about")

        self._apply_theme()

    def _on_segment_tab_clicked(self, widget, page_index):
        for btn in self.tab_buttons:
            btn.get_style_context().remove_class("active")
        widget.get_style_context().add_class("active")

        pages = ["settings", "history", "stats", "about"]
        self.stack.set_visible_child_name(pages[page_index])
        self.segmented_ctrl.queue_draw()
        if page_index == 1:
            self._refresh_history_cards()
        elif page_index == 2:
            self._refresh_stats_page()

    # --------------------------------------------------------------------------
    # Settings Tab (Apple Inset Grouped Rows)
    # --------------------------------------------------------------------------
    def _build_settings_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        content.set_margin_start(24)
        content.set_margin_end(24)
        content.set_margin_top(16)
        content.set_margin_bottom(20)
        scroll.add(content)

        # Section 1: Audio & Ducking
        lbl1 = Gtk.Label(label="Audio & Ducking")
        lbl1.get_style_context().add_class("micro-header")
        lbl1.set_xalign(0.0)
        content.pack_start(lbl1, False, False, 0)

        group1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        group1.get_style_context().add_class("settings-group")
        content.pack_start(group1, False, False, 0)

        # Duck Audio Switch
        row_duck, self.sw_duck = self._create_switch_row(
            "Duck Background Audio",
            "Automatically reduces media volume while dictating",
            self.config_data.get("duck_audio", True)
        )
        group1.pack_start(row_duck, False, False, 0)

        # Ducked Volume Slider
        row_vol, self.scale_duck_vol = self._create_scale_row(
            "Ducked Volume Level",
            "Target percentage for background audio attenuation",
            5, 50, 1,
            self.config_data.get("ducked_volume_percent", 15),
            unit="%"
        )
        group1.pack_start(row_vol, False, False, 0)

        # Sound Feedback Volume Slider
        row_snd, self.scale_snd_vol = self._create_scale_row(
            "Sound Effects Volume",
            "Soft cues when dictation starts, finishes, or closes",
            0, 100, 5,
            self.config_data.get("audible_feedback_volume", 85),
            unit="%"
        )
        group1.pack_start(row_snd, False, False, 0)

        # Section 2: HUD & Timing Behavior
        lbl2 = Gtk.Label(label="HUD & Telemetry")
        lbl2.get_style_context().add_class("micro-header")
        lbl2.set_xalign(0.0)
        content.pack_start(lbl2, False, False, 6)

        group2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        group2.get_style_context().add_class("settings-group")
        content.pack_start(group2, False, False, 0)

        # Countdown Timer Slider
        row_cd, self.scale_countdown = self._create_scale_row(
            "Clipboard Restore Timer",
            "How long dictated text stays ready to re-paste before your old clipboard returns",
            5, 30, 1,
            self.config_data.get("safety_countdown_seconds", 10),
            unit="s"
        )
        group2.pack_start(row_cd, False, False, 0)

        # WPM Speed Switch
        row_wpm, self.sw_wpm = self._create_switch_row(
            "Show Speaking Speed (WPM)",
            "Show your words-per-minute pace after each dictation",
            self.config_data.get("enable_wpm_achievement", True)
        )
        group2.pack_start(row_wpm, False, False, 0)

        # Real-Time Direct Typing Switch
        row_realtime, self.sw_realtime = self._create_switch_row(
            "Real-Time Direct Typing",
            "Stream words directly under your cursor as you speak (Ctrl + Alt)",
            self.config_data.get("enable_realtime_typing", False)
        )
        group2.pack_start(row_realtime, False, False, 0)

        # Section 3: History & Persistence
        lbl3 = Gtk.Label(label="History Retention")
        lbl3.get_style_context().add_class("micro-header")
        lbl3.set_xalign(0.0)
        content.pack_start(lbl3, False, False, 6)

        group3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        group3.get_style_context().add_class("settings-group")
        content.pack_start(group3, False, False, 0)

        row_max, self.scale_max_p = self._create_scale_row(
            "Saved Prompts Limit",
            "How many recent dictations stay in your local history",
            3, 20, 1,
            self.config_data.get("max_saved_prompts", 5),
            unit=" prompts"
        )
        group3.pack_start(row_max, False, False, 0)

        # Bottom Bar: Auto-Save Status Bar
        bar_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        bar_box.set_margin_top(16)
        bar_box.set_margin_bottom(8)
        content.pack_start(bar_box, False, False, 0)

        self.lbl_save_status = Gtk.Label()
        self.lbl_save_status.set_xalign(0.0)
        bar_box.pack_start(self.lbl_save_status, False, False, 0)

        return scroll

    def _create_switch_row(self, title: str, subtitle: str, active: bool):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        row.get_style_context().add_class("settings-row")

        text_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t_lbl = Gtk.Label(label=title)
        t_lbl.get_style_context().add_class("setting-title")
        t_lbl.set_xalign(0.0)
        text_vbox.pack_start(t_lbl, False, False, 0)

        s_lbl = Gtk.Label(label=subtitle)
        s_lbl.get_style_context().add_class("setting-description")
        s_lbl.set_line_wrap(True)
        s_lbl.set_xalign(0.0)
        text_vbox.pack_start(s_lbl, False, False, 0)

        row.pack_start(text_vbox, True, True, 0)

        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda w, p: self._trigger_auto_save())
        row.pack_end(sw, False, False, 0)
        return row, sw

    def _create_scale_row(self, title: str, subtitle: str, v_min, v_max, step, current, unit=""):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        row.get_style_context().add_class("settings-row")

        text_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t_lbl = Gtk.Label(label=title)
        t_lbl.get_style_context().add_class("setting-title")
        t_lbl.set_xalign(0.0)
        text_vbox.pack_start(t_lbl, False, False, 0)

        s_lbl = Gtk.Label(label=subtitle)
        s_lbl.get_style_context().add_class("setting-description")
        s_lbl.set_line_wrap(True)
        s_lbl.set_xalign(0.0)
        text_vbox.pack_start(s_lbl, False, False, 0)

        row.pack_start(text_vbox, True, True, 0)

        right_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        right_box.set_valign(Gtk.Align.CENTER)
        row.pack_end(right_box, False, False, 0)

        val_lbl = Gtk.Label()
        val_lbl.set_text(f"{int(current)}{unit}")
        val_lbl.get_style_context().add_class("scale-val-label")
        val_lbl.set_width_chars(6)
        val_lbl.set_xalign(1.0)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, v_min, v_max, step)
        scale.set_value(current)
        scale.set_draw_value(False)
        scale.connect("value-changed", lambda w: self._on_scale_value_changed(w, val_lbl, unit))

        right_box.pack_start(scale, False, False, 0)
        right_box.pack_start(val_lbl, False, False, 0)
        return row, scale

    def _on_scale_value_changed(self, scale: Gtk.Scale, val_lbl: Gtk.Label, unit: str):
        val_lbl.set_text(f"{int(scale.get_value())}{unit}")
        if self._scale_debounce_id:
            GLib.source_remove(self._scale_debounce_id)
        self._scale_debounce_id = GLib.timeout_add(250, self._debounced_scale_save)

    def _debounced_scale_save(self):
        self._scale_debounce_id = None
        self._trigger_auto_save()
        return False

    def _trigger_auto_save(self):
        if not hasattr(self, "sw_realtime") or not hasattr(self, "lbl_save_status"):
            return

        self.config_data["duck_audio"] = self.sw_duck.get_active()
        self.config_data["ducked_volume_percent"] = int(self.scale_duck_vol.get_value())
        self.config_data["audible_feedback_volume"] = int(self.scale_snd_vol.get_value())
        self.config_data["safety_countdown_seconds"] = int(self.scale_countdown.get_value())
        self.config_data["enable_wpm_achievement"] = self.sw_wpm.get_active()
        self.config_data["enable_realtime_typing"] = self.sw_realtime.get_active()
        self.config_data["max_saved_prompts"] = int(self.scale_max_p.get_value())
        self.config_data["theme_mode"] = self.theme_mode

        success = save_config(self.config_data)

        ctx = self.lbl_save_status.get_style_context()
        ctx.remove_class("save-status-ok")
        ctx.remove_class("save-status-err")
        if success:
            ctx.add_class("save-status-ok")
            self.lbl_save_status.set_text("✓ Saved")
        else:
            ctx.add_class("save-status-err")
            self.lbl_save_status.set_text("✗ Error saving config")

        if self._save_clear_timer_id:
            GLib.source_remove(self._save_clear_timer_id)
        self._save_clear_timer_id = GLib.timeout_add(1800, self._clear_save_status)

    def _clear_save_status(self):
        if hasattr(self, "lbl_save_status"):
            self.lbl_save_status.set_text("")
        self._save_clear_timer_id = None
        return False

    # --------------------------------------------------------------------------
    # Prompt History Tab (Raycast / Apple Notes Cards with 10s HUD Arming)
    # --------------------------------------------------------------------------
    def _build_history_page(self) -> Gtk.Widget:
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox.set_margin_start(20)
        vbox.set_margin_end(20)
        vbox.set_margin_top(16)
        vbox.set_margin_bottom(16)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        vbox.pack_start(top_bar, False, False, 0)

        h_title = Gtk.Label(label="Recent Prompts")
        h_title.get_style_context().add_class("micro-header")
        h_title.set_valign(Gtk.Align.CENTER)
        top_bar.pack_start(h_title, False, False, 0)

        # Spotlight-Style Search & Filter Bar
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Filter prompts...")
        self.search_entry.get_style_context().add_class("search-entry")
        self.search_entry.set_valign(Gtk.Align.CENTER)
        self.search_entry.connect("search-changed", self._on_search_filter_changed)
        top_bar.pack_start(self.search_entry, True, True, 12)

        btn_clear = Gtk.Button(label="Clear History")
        btn_clear.get_style_context().add_class("btn-secondary")
        btn_clear.set_valign(Gtk.Align.CENTER)
        btn_clear.connect("clicked", self._on_clear_history)
        top_bar.pack_end(btn_clear, False, False, 0)

        self.history_scroll = Gtk.ScrolledWindow()
        self.history_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox.pack_start(self.history_scroll, True, True, 0)

        self.cards_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.history_scroll.add(self.cards_box)

        self._refresh_history_cards()
        return vbox

    def _on_search_filter_changed(self, entry: Gtk.SearchEntry):
        query = entry.get_text().strip().lower()
        self._refresh_history_cards(query=query)

    def _refresh_history_cards(self, query: str = ""):
        for child in self.cards_box.get_children():
            self.cards_box.remove(child)

        prompts = self.history_mgr.load_prompts()
        if query:
            prompts = [p for p in prompts if query in p.get("text", "").lower()]

        if not prompts:
            empty_lbl = Gtk.Label()
            msg = f"No prompts match \"{query}\"." if query else "No dictation prompts recorded yet."
            empty_lbl.get_style_context().add_class("empty-history-lbl")
            empty_lbl.set_text(msg)
            empty_lbl.set_margin_top(60)
            self.cards_box.pack_start(empty_lbl, True, True, 0)
            self.cards_box.show_all()
            return

        for idx, item in enumerate(reversed(prompts)):
            card = self._create_history_card(item, idx + 1)
            self.cards_box.pack_start(card, False, False, 0)

        self.cards_box.show_all()

    def _create_history_card(self, item: dict, num: int) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("history-card")

        meta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        meta_row.set_valign(Gtk.Align.CENTER)
        card.pack_start(meta_row, False, False, 0)

        # Number Badge
        num_lbl = Gtk.Label(label=f"#{num}")
        num_lbl.get_style_context().add_class("badge-timestamp")
        meta_row.pack_start(num_lbl, False, False, 0)

        ts = item.get("timestamp", "")
        ts_short = ts.split(" ")[-1] if " " in ts else ts
        ts_lbl = Gtk.Label(label=f"🕒 {ts_short}")
        ts_lbl.get_style_context().add_class("badge-timestamp")
        meta_row.pack_start(ts_lbl, False, False, 0)

        wpm = item.get("wpm", 0)
        if wpm > 0:
            wpm_lbl = Gtk.Label(label=f"⚡ {wpm} WPM")
            wpm_lbl.get_style_context().add_class("badge-wpm")
            meta_row.pack_start(wpm_lbl, False, False, 0)

        wc = item.get("word_count", 0)
        if wc > 0:
            wc_lbl = Gtk.Label(label=f"📝 {wc} words")
            wc_lbl.get_style_context().add_class("badge-words")
            meta_row.pack_start(wc_lbl, False, False, 0)

        meta_row.pack_start(Gtk.Box(), True, True, 0)  # Spacer

        # "Copy & Arm (10s)" CTA Button
        raw_text = item.get("text", "")
        cd = int(self.config_data.get("safety_countdown_seconds", 10))
        btn_arm = Gtk.Button(label=f"⚡ Copy & Arm ({cd}s)")
        btn_arm.get_style_context().add_class("btn-arm-action")
        btn_arm.connect("clicked", lambda w, it=item: self._on_copy_and_arm(w, it))
        meta_row.pack_end(btn_arm, False, False, 0)

        # Prompt text body in inset reading container
        text_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        text_container.get_style_context().add_class("prompt-text-box")
        card.pack_start(text_container, False, False, 2)

        txt_lbl = Gtk.Label()
        txt_lbl.set_line_wrap(True)
        txt_lbl.set_xalign(0.0)
        txt_lbl.set_selectable(True)
        txt_lbl.get_style_context().add_class("prompt-text")
        txt_lbl.set_text(raw_text)
        text_container.pack_start(txt_lbl, False, False, 0)

        return card

    def _on_copy_and_arm(self, button: Gtk.Button, item: dict):
        """
        1. Backs up previous user clipboard.
        2. Copies prompt text to clipboard.
        3. Spawns bottom Wispr Flow HUD docked on taskbar with 10-second countdown.
        4. When 10s timer finishes, restores previous clipboard & closes HUD!
        """
        text = item.get("text", "")
        word_count = item.get("word_count", 0)
        # Disarm any previous ongoing arming thread
        self._hud_countdown_stop.set()
        time.sleep(0.04)
        self._hud_countdown_stop.clear()

        # Reset any previous active button label
        if self._active_button_cleanup:
            try:
                self._active_button_cleanup()
            except Exception:
                pass

        prev_clipboard = ""
        if _adapter:
            try:
                prev_clipboard = _adapter.get_clipboard_text()
            except Exception:
                prev_clipboard = ""

        # Copy to clipboard
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        clipboard.store()

        if _adapter:
            try:
                _adapter.copy_to_clipboard(text)
            except Exception:
                pass

        # Visual button feedback
        button.set_label("✓ Armed (10s)")
        button.get_style_context().add_class("armed")

        def _reset_btn():
            button.set_label("⚡ Copy & Arm (10s)")
            button.get_style_context().remove_class("armed")
        self._active_button_cleanup = _reset_btn

        play_audio("4_pasted_done")

        # Spawn bottom Wispr Flow HUD overlay
        if self._hud_subproc and self._hud_subproc.poll() is None:
            try:
                self._hud_subproc.terminate()
            except Exception:
                pass

        hud_script = os.path.join(SRC_DIR, "hud.py")
        try:
            self._hud_subproc = subprocess.Popen(
                [sys.executable, hud_script, "Pasted"],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            print(f"[Settings] Error launching HUD: {e}", file=sys.stderr)

        countdown_duration = self.config_data.get("safety_countdown_seconds", 10)
        item_wpm = int(item.get("wpm", 0))

        def _countdown_worker():
            for sec in range(countdown_duration, 0, -1):
                if self._hud_countdown_stop.is_set():
                    return
                # Update button label on GTK main thread
                GLib.idle_add(button.set_label, f"✓ Armed ({sec}s)")

                # Update bottom HUD stdin with pasted countdown
                if self._hud_subproc and self._hud_subproc.poll() is None and self._hud_subproc.stdin:
                    try:
                        cmd = f"pasted:{sec}:{item_wpm}:0:0:{word_count}:0\n".encode("utf-8")
                        self._hud_subproc.stdin.write(cmd)
                        self._hud_subproc.stdin.flush()
                    except Exception:
                        pass
                time.sleep(1.0)

            if self._hud_countdown_stop.is_set():
                return

            # Timer expired: restore previous clipboard buffer!
            if prev_clipboard and _adapter:
                try:
                    _adapter.copy_to_clipboard(prev_clipboard)
                    print("[Settings] Restored previous user clipboard buffer.", flush=True)
                except Exception:
                    pass

            # Reset button label on GTK main thread
            GLib.idle_add(_reset_btn)

            # Close bottom HUD
            if self._hud_subproc and self._hud_subproc.poll() is None:
                try:
                    if self._hud_subproc.stdin:
                        self._hud_subproc.stdin.write(b"close\n")
                        self._hud_subproc.stdin.flush()
                    self._hud_subproc.terminate()
                except Exception:
                    pass

        t = threading.Thread(target=_countdown_worker, daemon=True)
        t.start()

    def _on_clear_history(self, widget):
        if os.path.exists(self.history_mgr.state_file):
            try:
                os.remove(self.history_mgr.state_file)
            except Exception:
                pass
        self._refresh_history_cards()

    # --------------------------------------------------------------------------
    # Stats / Telemetry Scorecard Tab
    # --------------------------------------------------------------------------
    def _build_stats_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self.stats_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.stats_content.set_margin_start(24)
        self.stats_content.set_margin_end(24)
        self.stats_content.set_margin_top(16)
        self.stats_content.set_margin_bottom(22)
        scroll.add(self.stats_content)

        self._cost_save_timer_id = None
        self._refresh_stats_page()
        return scroll

    def _get_comparison_cost(self) -> float:
        try:
            val = float(self.config_data.get("comparison_monthly_cost_usd", 15.0))
            return max(0.0, val)
        except Exception:
            return 15.0

    def _on_monthly_cost_changed(self, entry: Gtk.Entry):
        raw = entry.get_text().strip().lstrip("$").strip()
        try:
            cost = max(0.0, float(raw)) if raw else 0.0
        except ValueError:
            return
        self.config_data["comparison_monthly_cost_usd"] = round(cost, 2)
        days = int(self._last_stats_days)
        months_billed = max(1, math.ceil(days / 30.0))
        saved = int(round(months_billed * cost))
        yearly = int(round(cost * 12.0))
        m_lbl = "1 month billed" if months_billed == 1 else f"{months_billed} months billed"
        if hasattr(self, "lbl_kpi_saved"):
            self.lbl_kpi_saved.set_text(f"${saved:,}")
        if hasattr(self, "lbl_kpi_saved_sub"):
            self.lbl_kpi_saved_sub.set_text(m_lbl)
        if hasattr(self, "lbl_yearly_proj"):
            self.lbl_yearly_proj.set_text(f"Saves ${yearly:,}/year")
        if self._cost_save_timer_id:
            GLib.source_remove(self._cost_save_timer_id)
        self._cost_save_timer_id = GLib.timeout_add(350, self._save_cost_debounced)

    def _save_cost_debounced(self):
        save_config(self.config_data)
        self._cost_save_timer_id = None
        return False

    def _make_kpi_card(self, label: str, value: str, sub: str, val_cls: str = "kpi-value", highlight: bool = False):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.get_style_context().add_class("kpi-card-highlight" if highlight else "kpi-card")
        card.set_hexpand(True)

        l_top = Gtk.Label(label=label.upper())
        l_top.get_style_context().add_class("kpi-label")
        l_top.set_xalign(0.0)
        card.pack_start(l_top, False, False, 0)

        l_val = Gtk.Label(label=value)
        l_val.get_style_context().add_class(val_cls)
        l_val.set_xalign(0.0)
        card.pack_start(l_val, False, False, 2)

        l_sub = Gtk.Label(label=sub)
        l_sub.get_style_context().add_class("kpi-sub")
        l_sub.set_line_wrap(True)
        l_sub.set_xalign(0.0)
        card.pack_start(l_sub, False, False, 0)
        return card, l_val, l_sub

    def _make_pace_row(self, label: str, wpm: float, max_wpm: float, bar_cls: str, muted: bool = False, note: str = ""):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl = Gtk.Label(label=label)
        lbl.get_style_context().add_class("pace-label-muted" if muted else "pace-label")
        lbl.set_xalign(0.0)
        row.pack_start(lbl, False, False, 0)

        track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        track.get_style_context().add_class("pace-bar-track")
        track.set_valign(Gtk.Align.CENTER)
        track.set_hexpand(True)
        ratio = max(0.03, min(1.0, float(wpm) / max(1.0, max_wpm)))
        bar = Gtk.DrawingArea()
        bar.set_size_request(12, 12)
        def _draw_bar(w, cr, r=ratio, cls=bar_cls):
            alloc = w.get_allocation()
            fill_w = max(12.0, alloc.width * r)
            rad = alloc.height / 2.0
            h = alloc.height
            # Subtle 45 WPM typing baseline marker
            base_x = alloc.width * (45.0 / max(1.0, max_wpm))
            if base_x > 2:
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.22) if self.theme_mode != "light" else cr.set_source_rgba(0.06, 0.09, 0.16, 0.18)
                cr.set_line_width(1.0)
                cr.move_to(base_x, 0)
                cr.line_to(base_x, h)
                cr.stroke()
            # Rounded gradient bar
            pat = cairo.LinearGradient(0, 0, fill_w, 0)
            if cls == "pace-bar-ok":
                if self.theme_mode == "light":
                    pat.add_color_stop_rgb(0.0, 0.02, 0.59, 0.41)
                    pat.add_color_stop_rgb(1.0, 0.016, 0.47, 0.34)
                else:
                    pat.add_color_stop_rgb(0.0, 0.06, 0.73, 0.51)
                    pat.add_color_stop_rgb(1.0, 0.20, 0.92, 0.55)
            elif cls == "pace-bar-accent":
                if self.theme_mode == "light":
                    pat.add_color_stop_rgb(0.0, 0.01, 0.52, 0.78)
                    pat.add_color_stop_rgb(1.0, 0.01, 0.41, 0.63)
                else:
                    pat.add_color_stop_rgb(0.0, 0.05, 0.65, 0.91)
                    pat.add_color_stop_rgb(1.0, 0.22, 0.74, 0.97)
            else:
                c = 0.42 if self.theme_mode == "light" else 0.52
                pat.add_color_stop_rgb(0.0, c, c + 0.05, c + 0.12)
                pat.add_color_stop_rgb(1.0, c, c + 0.05, c + 0.12)
            cr.set_source(pat)
            cr.new_sub_path()
            cr.arc(fill_w - rad, rad, rad, -1.5708, 0)
            cr.arc(fill_w - rad, h - rad, rad, 0, 1.5708)
            cr.arc(rad, h - rad, rad, 1.5708, 3.1416)
            cr.arc(rad, rad, rad, 3.1416, 4.7124)
            cr.close_path()
            cr.fill()
            return False
        bar.connect("draw", _draw_bar)
        track.pack_start(bar, True, True, 0)
        row.pack_start(track, True, True, 0)

        val_txt = f"{int(round(wpm))} WPM" + (f"  ({note})" if note else "")
        val = Gtk.Label(label=val_txt)
        val.get_style_context().add_class("pace-val")
        val.set_width_chars(14)
        val.set_xalign(1.0)
        row.pack_end(val, False, False, 0)
        return row

    def _refresh_stats_page(self):
        for child in self.stats_content.get_children():
            self.stats_content.remove(child)

        t = self.history_mgr.load_telemetry()
        total_words = int(t.get("total_words", 0))
        total_sessions = int(t.get("total_sessions", 0))
        avg_wpm = float(t.get("average_wpm", 0.0))
        best_wpm = int(t.get("best_wpm", 0))
        last_wpm = int(t.get("last_wpm", 0))
        last_words = int(t.get("last_words", 0))
        avg_init = float(t.get("avg_initiation_seconds", 0.0))
        started_at = str(t.get("started_at", ""))
        days = int(t.get("days_active", 1))
        self._last_stats_days = days

        monthly_cost = self._get_comparison_cost()
        months_billed = max(1, math.ceil(days / 30.0))
        money_saved = int(round(months_billed * monthly_cost))
        yearly_saved = int(round(monthly_cost * 12.0))
        speed_mult = (avg_wpm / 45.0) if avg_wpm > 0 else 0.0
        peak_mult = (best_wpm / 45.0) if best_wpm > 0 else 0.0
        sessions_per_day = total_sessions / max(1, days)
        words_per_day = total_words / max(1, days)
        speak_mins = (total_words / avg_wpm) if (total_words > 0 and avg_wpm > 0) else 0.0
        type_45_mins = (total_words / 45.0) if total_words > 0 else 0.0
        type_80_mins = (total_words / 80.0) if total_words > 0 else 0.0
        mins_saved = max(0.0, type_45_mins - speak_mins)
        mins_saved_fast = max(0.0, type_80_mins - speak_mins)
        time_saved_str = format_duration_smart(mins_saved)
        time_saved_fast_str = format_duration_smart(mins_saved_fast)

        # 1. Zero-Duplication KPI Scorecard (Row 1: 3 cards | Row 2: 2 cards)
        kpi_row1 = Gtk.Grid()
        kpi_row1.set_column_spacing(12)
        kpi_row1.set_column_homogeneous(True)
        self.stats_content.pack_start(kpi_row1, False, False, 0)

        kpi_row2 = Gtk.Grid()
        kpi_row2.set_column_spacing(12)
        kpi_row2.set_column_homogeneous(True)
        self.stats_content.pack_start(kpi_row2, False, False, 0)

        words_sub = f"{words_per_day:,.1f} / day" if total_words > 0 else "Starts next dictation"
        c_words, _, _ = self._make_kpi_card("Total Words", format_word_scale(total_words), words_sub, "kpi-value-accent")

        m_lbl = "1 month billed" if months_billed == 1 else f"{months_billed} months billed"
        c_saved, self.lbl_kpi_saved, self.lbl_kpi_saved_sub = self._make_kpi_card(
            "Money Saved", f"${money_saved:,}", m_lbl, "kpi-value-ok", highlight=True
        )

        sess_sub = f"{sessions_per_day:,.1f} / day" if total_sessions > 0 else "No sessions yet"
        c_sess, _, _ = self._make_kpi_card("Total Sessions", f"{total_sessions:,}", sess_sub, "kpi-value")

        day_lbl = "1 day" if days == 1 else f"{days} days"
        c_best, _, _ = self._make_kpi_card(
            "Best Speed", f"{best_wpm} WPM", f"Avg {avg_wpm:.0f} WPM · {speed_mult:.1f}× typing" if avg_wpm > 0 else "No sessions yet", "kpi-value"
        )
        c_days, _, _ = self._make_kpi_card("Active Span", day_lbl, f"Since {started_at}", "kpi-value")
        c_spent, _, _ = self._make_kpi_card(
            "Time Spent", format_duration_smart(speak_mins),
            f"{format_duration_smart(mins_saved)} saved" if total_words > 0 else "Starts next dictation",
            "kpi-value-accent"
        )

        kpi_row1.attach(c_words, 0, 0, 1, 1)
        kpi_row1.attach(c_saved, 1, 0, 1, 1)
        kpi_row1.attach(c_sess, 2, 0, 1, 1)
        kpi_row2.attach(c_best, 0, 0, 1, 1)
        kpi_row2.attach(c_days, 1, 0, 1, 1)
        kpi_row2.attach(c_spent, 2, 0, 1, 1)

        # 1b. Time Saved Breakdown Card (vs 45 WPM avg & 80 WPM fast typing)
        ts_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        ts_card.get_style_context().add_class("kpi-card")
        ts_card.set_homogeneous(True)
        self.stats_content.pack_start(ts_card, False, False, 0)

        for lbl_txt, val_txt, val_cls in [
            ("By Hand (45 WPM)", format_duration_smart(type_45_mins), "kpi-sub"),
            ("Fast Typing (80 WPM)", format_duration_smart(type_80_mins), "kpi-sub"),
            ("Saved vs Avg", time_saved_str, "savings-highlight"),
            ("Saved vs Fast", time_saved_fast_str, "savings-highlight"),
        ]:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            lt = Gtk.Label(label=lbl_txt.upper())
            lt.get_style_context().add_class("kpi-label")
            lt.set_xalign(0.0)
            col.pack_start(lt, False, False, 0)
            lv = Gtk.Label(label=val_txt)
            lv.get_style_context().add_class("setting-title" if val_cls == "kpi-sub" else "savings-highlight")
            lv.set_xalign(0.0)
            col.pack_start(lv, False, False, 0)
            ts_card.pack_start(col, True, True, 0)

        # 2. Savings Calculator Card
        h_sav = Gtk.Label(label="💰 Savings Calculator")
        h_sav.get_style_context().add_class("micro-header")
        h_sav.set_xalign(0.0)
        self.stats_content.pack_start(h_sav, False, False, 0)

        sav_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        sav_card.get_style_context().add_class("kpi-card")
        self.stats_content.pack_start(sav_card, False, False, 0)

        sav_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sav_t = Gtk.Label(label="Monthly Voice-Typing Plan (USD)")
        sav_t.get_style_context().add_class("setting-title")
        sav_t.set_xalign(0.0)
        sav_left.pack_start(sav_t, False, False, 0)

        sav_d = Gtk.Label(label="Wispr Flow Pro pricing as of December 2026: $15/mo.")
        sav_d.get_style_context().add_class("setting-description")
        sav_d.set_line_wrap(True)
        sav_d.set_xalign(0.0)
        sav_left.pack_start(sav_d, False, False, 0)

        self.lbl_yearly_proj = Gtk.Label(label=f"Saves ${yearly_saved:,}/year")
        self.lbl_yearly_proj.get_style_context().add_class("savings-highlight")
        self.lbl_yearly_proj.set_xalign(0.0)
        sav_left.pack_start(self.lbl_yearly_proj, False, False, 2)
        sav_card.pack_start(sav_left, True, True, 0)

        cost_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cost_box.set_valign(Gtk.Align.CENTER)
        dollar_lbl = Gtk.Label(label="$")
        dollar_lbl.get_style_context().add_class("setting-title")
        cost_box.pack_start(dollar_lbl, False, False, 0)

        entry_cost = Gtk.Entry()
        entry_cost.set_text(f"{monthly_cost:g}")
        entry_cost.set_width_chars(4)
        entry_cost.set_alignment(1.0)
        entry_cost.get_style_context().add_class("cost-entry")
        entry_cost.connect("changed", self._on_monthly_cost_changed)
        cost_box.pack_start(entry_cost, False, False, 0)

        mo_lbl = Gtk.Label(label="/mo")
        mo_lbl.get_style_context().add_class("setting-description")
        cost_box.pack_start(mo_lbl, False, False, 0)
        sav_card.pack_end(cost_box, False, False, 0)

        # 3. Pace Comparison Card
        h_pace = Gtk.Label(label="⚡ Speed vs Typing")
        h_pace.get_style_context().add_class("micro-header")
        h_pace.set_xalign(0.0)
        self.stats_content.pack_start(h_pace, False, False, 0)

        pace_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        pace_card.get_style_context().add_class("kpi-card")
        self.stats_content.pack_start(pace_card, False, False, 0)

        max_wpm = max(100.0, float(best_wpm) * 1.10, avg_wpm, 80.0)
        pace_card.pack_start(self._make_pace_row("Average Typing", 45, max_wpm, "pace-bar-muted", muted=True, note="1.0×"), False, False, 0)
        pace_card.pack_start(self._make_pace_row("Fast Typing", 80, max_wpm, "pace-bar-muted", muted=True, note="1.8×"), False, False, 0)
        pace_card.pack_start(self._make_pace_row("Your Average", avg_wpm, max_wpm, "pace-bar-accent", note=f"{speed_mult:.1f}×" if speed_mult > 0 else ""), False, False, 0)
        pace_card.pack_start(self._make_pace_row("Your Best", best_wpm, max_wpm, "pace-bar-ok", note=f"{peak_mult:.1f}×" if peak_mult > 0 else ""), False, False, 0)

        time_txt = f"Speaking at {avg_wpm:.0f} WPM saves {time_saved_str} vs average hand typing." if total_words > 0 else "Word counter tracks speaking time from your next dictation."
        time_lbl = Gtk.Label(label=time_txt)
        time_lbl.get_style_context().add_class("kpi-sub")
        time_lbl.set_xalign(0.0)
        time_lbl.set_margin_top(2)
        pace_card.pack_start(time_lbl, False, False, 0)

        # 4. Achievements Grid (2x4)
        ach_hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        h_ach = Gtk.Label(label="🏆 Achievements")
        h_ach.get_style_context().add_class("micro-header")
        h_ach.set_xalign(0.0)
        ach_hdr_row.pack_start(h_ach, False, False, 0)
        ach_count_lbl = Gtk.Label()
        ach_count_lbl.get_style_context().add_class("badge-timestamp")
        ach_hdr_row.pack_end(ach_count_lbl, False, False, 0)
        self.stats_content.pack_start(ach_hdr_row, False, False, 0)

        ach_grid = Gtk.Grid()
        ach_grid.set_row_spacing(10)
        ach_grid.set_column_spacing(10)
        ach_grid.set_column_homogeneous(True)
        self.stats_content.pack_start(ach_grid, False, False, 0)

        milestones = [
            # Sessions (6)
            ("🎯 First Words", total_sessions >= 1, "First dictation", f"{max(0, 1 - total_sessions)} left"),
            ("✨ Warm-Up", total_sessions >= 10, "10 sessions", f"{max(0, 10 - total_sessions)} left"),
            ("🔥 Daily Habit", total_sessions >= 100, "100 sessions", f"{max(0, 100 - total_sessions)} left"),
            ("🛠️ Regular", total_sessions >= 500, "500 sessions", f"{max(0, 500 - total_sessions)} left"),
            ("👑 Power User", total_sessions >= 1000, "1K sessions", f"{max(0, 1000 - total_sessions):,} left"),
            ("🏛️ Legend", total_sessions >= 5000, "5K sessions", f"{max(0, 5000 - total_sessions):,} left"),
            # Words (6)
            ("💬 First Paragraph", total_words >= 100, "100 words", f"{max(0, 100 - total_words):,} left"),
            ("📝 First Essay", total_words >= 1000, "1K words", f"{max(0, 1000 - total_words):,} left"),
            ("📚 Short Story", total_words >= 10000, "10K words", f"{max(0, 10000 - total_words):,} left"),
            ("📖 Novella", total_words >= 50000, "50K words", f"{max(0, 50000 - total_words):,} left"),
            ("🚀 Novel Club", total_words >= 100000, "100K words", f"{max(0, 100000 - total_words):,} left"),
            ("🌌 Half Million", total_words >= 500000, "500K words", f"{max(0, 500000 - total_words):,} left"),
            # Speed (4)
            ("💨 Brisk Speaker", best_wpm >= 120, "120+ WPM", f"{max(0, 120 - best_wpm)} WPM left"),
            ("⚡ Cruising Speed", best_wpm >= 150, "150+ WPM", f"{max(0, 150 - best_wpm)} WPM left"),
            ("🚄 Rocket Voice", best_wpm >= 200, "200+ WPM", f"{max(0, 200 - best_wpm)} WPM left"),
            ("🏆 Elite Pace", best_wpm >= 250, "250+ WPM", f"{max(0, 250 - best_wpm)} WPM left"),
            # Span & Time Saved (4)
            ("📅 Week One", days >= 7, "7 active days", f"{max(0, 7 - days)}d left"),
            ("🗓️ Month Club", days >= 30, "30 active days", f"{max(0, 30 - days)}d left"),
            ("💎 Quarter Year", days >= 90, "90 active days", f"{max(0, 90 - days)}d left"),
            ("⏱️ Hour Reclaimed", mins_saved >= 60.0, "1 hr saved", f"{max(1, int(round(60.0 - mins_saved)))}m left"),
        ]
        unlocked_cnt = sum(1 for m in milestones if m[1])
        ach_count_lbl.set_text(f"{unlocked_cnt} / {len(milestones)} unlocked")
        for idx, (title, unlocked, target, rem_txt) in enumerate(milestones):
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            card.get_style_context().add_class("ach-card-unlocked" if unlocked else "ach-card")
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tl = Gtk.Label(label=title)
            tl.get_style_context().add_class("ach-title" if unlocked else "ach-title-locked")
            tl.set_xalign(0.0)
            vb.pack_start(tl, False, False, 0)
            sl = Gtk.Label(label=target)
            sl.get_style_context().add_class("kpi-sub")
            sl.set_xalign(0.0)
            vb.pack_start(sl, False, False, 0)
            card.pack_start(vb, True, True, 0)

            badge = Gtk.Label(label="✓ Unlocked" if unlocked else rem_txt)
            badge.get_style_context().add_class("ach-badge-ok" if unlocked else "ach-badge-locked")
            badge.set_valign(Gtk.Align.CENTER)
            card.pack_end(badge, False, False, 0)
            ach_grid.attach(card, idx % 2, idx // 2, 1, 1)

        # 5. Footer Bar
        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        foot.set_margin_top(4)
        init_txt = f"{avg_init:.2f}s avg start" if avg_init > 0 else "start time pending"
        summary = Gtk.Label(label=f"Last dictation: {last_wpm} WPM · {last_words} words · {init_txt}")
        summary.get_style_context().add_class("meta-footer-lbl")
        foot.pack_start(summary, False, False, 0)

        btn_refresh = Gtk.Button(label="🔄 Refresh")
        btn_refresh.get_style_context().add_class("btn-secondary")
        btn_refresh.connect("clicked", lambda w: self._refresh_stats_page())
        foot.pack_end(btn_refresh, False, False, 0)
        self.stats_content.pack_start(foot, False, False, 0)

        self.stats_content.show_all()

    # --------------------------------------------------------------------------
    # About Tab (Real Architecture & System Mechanics)
    # --------------------------------------------------------------------------
    def _build_about_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        content.set_margin_start(24)
        content.set_margin_end(24)
        content.set_margin_top(18)
        content.set_margin_bottom(22)
        scroll.add(content)

        # 1. Hero Header Card
        hero_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hero_card.get_style_context().add_class("history-card")
        content.pack_start(hero_card, False, False, 0)

        hero_title = Gtk.Label(label="Free Antigravity Voice Dictation")
        hero_title.get_style_context().add_class("about-hero-title")
        hero_title.set_line_wrap(True)
        hero_title.set_xalign(0.0)
        hero_card.pack_start(hero_title, False, False, 0)

        hero_sub = Gtk.Label(label="Talk faster than you type. Free, lightweight dictation for everyday PCs.")
        hero_sub.get_style_context().add_class("about-hero-sub")
        hero_sub.set_line_wrap(True)
        hero_sub.set_xalign(0.0)
        hero_card.pack_start(hero_sub, False, False, 0)

        # 2. Section Header: HOW IT WORKS
        h_arch = Gtk.Label(label="Why It Feels Easy")
        h_arch.get_style_context().add_class("micro-header")
        h_arch.set_xalign(0.0)
        content.pack_start(h_arch, False, False, 0)

        arch_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        arch_card.get_style_context().add_class("history-card")
        content.pack_start(arch_card, False, False, 0)

        features = [
            ("Free & light on your PC", "No paid plan and no heavy local AI model. Runs comfortably on everyday hardware."),
            ("Faster than typing", "Typing averages 40–50 WPM. Talking lets you dump full thoughts at 150–200+ WPM."),
            ("Works in any app", "Speak freely while glancing anywhere — just leave your cursor in the text box when you finish."),
            ("Click HUD to mute", "Click directly on the floating HUD while listening to mute or unmute your mic instantly."),
            ("Private & local history", "Recent prompts stay strictly on your own computer inside your user config folder."),
            ("Safe cancel anytime", "Press Escape to stop without pasting; your words stay saved in Recent Prompts.")
        ]

        for title, desc in features:
            item_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            lbl_title = Gtk.Label(label=title)
            lbl_title.get_style_context().add_class("about-item-title")
            lbl_title.set_xalign(0.0)
            item_box.pack_start(lbl_title, False, False, 0)

            lbl_desc = Gtk.Label(label=desc)
            lbl_desc.get_style_context().add_class("about-item-desc")
            lbl_desc.set_line_wrap(True)
            lbl_desc.set_xalign(0.0)
            lbl_desc.set_margin_start(0)
            item_box.pack_start(lbl_desc, False, False, 0)

            arch_card.pack_start(item_box, False, False, 2)

        # 3. Section Header: GLOBAL SHORTCUTS
        h_keys = Gtk.Label(label="Keyboard Shortcuts")
        h_keys.get_style_context().add_class("micro-header")
        h_keys.set_xalign(0.0)
        content.pack_start(h_keys, False, False, 0)

        keys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        keys_card.get_style_context().add_class("settings-group")
        content.pack_start(keys_card, False, False, 0)

        shortcuts = [
            ("Right Alt / Alt + Shift", "Dictate & Paste", "Start or finish dictation and paste into your active text box"),
            ("Right Ctrl", "Finish (while listening)", "Stop recording and paste immediately"),
            ("Ctrl + Alt", "Live Typing", "Stream words straight under your cursor as you speak"),
            ("Super + Alt / Ctrl + Alt + N", "Quick Note", "Save a short voice note without pasting"),
            ("Ctrl + Alt + M", "Mute / Unmute", "Toggle mic mute (or just click the HUD)"),
            ("Escape", "Silent Cancel", "Save text to history without pasting or error popup"),
            ("Ctrl + Shift + S", "Settings", "Open this preferences & history window")
        ]

        for key_combo, name, desc in shortcuts:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.get_style_context().add_class("settings-row")

            lbl_combo = Gtk.Label(label=key_combo)
            lbl_combo.get_style_context().add_class("keycap-badge")
            lbl_combo.set_xalign(0.0)
            lbl_combo.set_valign(Gtk.Align.CENTER)
            row.pack_start(lbl_combo, False, False, 0)

            text_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t_lbl = Gtk.Label(label=name)
            t_lbl.get_style_context().add_class("shortcut-name")
            t_lbl.set_xalign(0.0)
            text_vbox.pack_start(t_lbl, False, False, 0)

            d_lbl = Gtk.Label(label=desc)
            d_lbl.get_style_context().add_class("shortcut-desc")
            d_lbl.set_line_wrap(True)
            d_lbl.set_xalign(0.0)
            text_vbox.pack_start(d_lbl, False, False, 0)

            row.pack_start(text_vbox, True, True, 4)
            keys_card.pack_start(row, False, False, 0)

        # 4. Credits Card
        h_cred = Gtk.Label(label="Credits")
        h_cred.get_style_context().add_class("micro-header")
        h_cred.set_xalign(0.0)
        content.pack_start(h_cred, False, False, 0)

        cred_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cred_card.get_style_context().add_class("history-card")
        content.pack_start(cred_card, False, False, 0)

        cred_lbl = Gtk.Label(label="Thanks to Google for offering the Google AI Pro trial — this project was built with it.")
        cred_lbl.get_style_context().add_class("about-item-desc")
        cred_lbl.set_line_wrap(True)
        cred_lbl.set_xalign(0.0)
        cred_card.pack_start(cred_lbl, False, False, 0)

        # 5. Runtime & Config Info Card
        meta_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        meta_box.set_margin_top(4)

        cfg_lbl = Gtk.Label(label=f"Config: {USER_CONFIG_DIR}")
        cfg_lbl.get_style_context().add_class("meta-footer-lbl")
        meta_box.pack_start(cfg_lbl, False, False, 0)

        meta_box.pack_start(Gtk.Box(), True, True, 0)

        daemon_lbl = Gtk.Label(label=_get_service_status_label())
        daemon_lbl.get_style_context().add_class("meta-footer-lbl")
        meta_box.pack_end(daemon_lbl, False, False, 0)

        content.pack_start(meta_box, False, False, 0)

        return scroll

def show_settings_gui():
    win = SettingsAndAboutWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()

if __name__ == "__main__":
    show_settings_gui()
