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
    PROJECT_ROOT
)
from prompt_history import PromptHistoryManager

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

CSS_DATA_DARK = """
/* ==========================================================================
   Antigravity Voice — macOS Sequoia / VisionOS Obsidian Dark Theme
   ========================================================================== */

* {
    all: unset;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Ubuntu", sans-serif;
    color: #f1f5f9;
}

window.obsidian-window {
    background-color: transparent;
}

.glass-surface {
    background: linear-gradient(180deg, rgba(22, 27, 34, 0.94) 0%, rgba(10, 13, 18, 0.98) 100%);
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}

/* Header Bar & Traffic Lights */
.header-bar {
    padding: 12px 18px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.traffic-light {
    border-radius: 6px;
    min-width: 12px;
    min-height: 12px;
    padding: 0;
    margin: 0;
}
.traffic-close {
    background-color: #ff5f56;
    border: 1px solid #e0443e;
}
.traffic-close:hover {
    background-color: #ff3b30;
    box-shadow: 0 0 6px rgba(255, 59, 48, 0.6);
}
.traffic-min {
    background-color: #ffbd2e;
    border: 1px solid #dea123;
}
.traffic-min:hover {
    background-color: #ffaa00;
    box-shadow: 0 0 6px rgba(255, 170, 0, 0.6);
}
.traffic-max {
    background-color: #27c93f;
    border: 1px solid #1aab29;
}
.traffic-max:hover {
    background-color: #24b839;
    box-shadow: 0 0 6px rgba(39, 201, 63, 0.6);
}

/* Apple Segmented Pill Controller */
.segmented-control {
    background-color: rgba(0, 0, 0, 0.45);
    border-radius: 18px;
    padding: 3px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.segment-btn {
    padding: 5px 16px;
    border-radius: 15px;
    font-size: 12px;
    font-weight: 500;
    color: #94a3b8;
    background: transparent;
    transition: all 180ms ease;
}

.segment-btn:hover {
    color: #f8fafc;
    background-color: rgba(255, 255, 255, 0.06);
}

.segment-btn.active {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.18) 0%, rgba(255, 255, 255, 0.08) 100%);
    color: #ffffff;
    font-weight: 600;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4);
    border: 1px solid rgba(255, 255, 255, 0.12);
}

/* Micro Headers */
.micro-header {
    font-size: 10.5px;
    font-weight: 700;
    color: #64748b;
    margin-top: 14px;
    margin-bottom: 6px;
    margin-left: 4px;
}

/* Inset Grouped Settings Cards */
.settings-group {
    background-color: rgba(255, 255, 255, 0.035);
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.06);
    padding: 2px 0;
    margin-bottom: 12px;
}

.settings-row {
    padding: 11px 16px;
    min-height: 42px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
}
.settings-row:last-child {
    border-bottom: none;
}

.setting-title {
    font-size: 13px;
    font-weight: 500;
    color: #f8fafc;
}

.setting-description {
    font-size: 11px;
    color: #94a3b8;
}

/* Apple iOS/macOS Toggle Switches */
switch {
    font-size: 0px;
    color: transparent;
    background-color: rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    min-width: 44px;
    min-height: 24px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    transition: all 200ms ease;
    box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.35);
}

switch label {
    opacity: 0;
    font-size: 0px;
    color: transparent;
}

switch:checked {
    background: linear-gradient(180deg, #30d158 0%, #28cd41 100%);
    border: 1px solid rgba(48, 209, 88, 0.5);
    box-shadow: 0 0 10px rgba(48, 209, 88, 0.35);
}

switch slider {
    background: #ffffff;
    border-radius: 10px;
    min-width: 20px;
    min-height: 20px;
    margin: 2px;
    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.45);
}

/* Radio Buttons */
radiobutton {
    padding: 6px 4px;
    font-size: 12px;
    color: #cbd5e1;
}
radiobutton:hover {
    color: #ffffff;
}
radiobutton radio {
    min-width: 16px;
    min-height: 16px;
    margin-right: 8px;
    border-radius: 9px;
    border: 1.5px solid rgba(255, 255, 255, 0.35);
    background-color: rgba(255, 255, 255, 0.08);
}
radiobutton radio:checked {
    border-color: #38bdf8;
    background-color: #38bdf8;
}

/* Precision Range Sliders */
scale {
    min-height: 24px;
    min-width: 140px;
}

scale trough {
    min-height: 4px;
    border-radius: 2px;
    background-color: rgba(255, 255, 255, 0.12);
    border: none;
}

scale highlight {
    min-height: 4px;
    border-radius: 2px;
    background: linear-gradient(90deg, #0071e3 0%, #38bdf8 100%);
}

scale slider {
    min-width: 16px;
    min-height: 16px;
    border-radius: 8px;
    background: #ffffff;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.5);
    margin: -6px 0;
}

scale slider:hover {
    box-shadow: 0 0 0 4px rgba(56, 189, 248, 0.25), 0 2px 6px rgba(0, 0, 0, 0.5);
}

.scale-val-label {
    font-size: 9.5px;
    color: #94a3b8;
}

/* Search Entry */
entry.search-entry {
    background-color: rgba(255, 255, 255, 0.05);
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    padding: 7px 12px;
    color: #f8fafc;
    font-size: 12px;
}
entry.search-entry:focus {
    border-color: rgba(56, 189, 248, 0.5);
    background-color: rgba(255, 255, 255, 0.08);
    box-shadow: 0 0 8px rgba(56, 189, 248, 0.25);
}

/* Raycast / Apple Notes Prompt Cards */
.history-card {
    background-color: rgba(255, 255, 255, 0.035);
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.06);
    padding: 14px 16px;
    margin-bottom: 10px;
    transition: all 180ms ease;
}

.history-card:hover {
    background-color: rgba(255, 255, 255, 0.055);
    border-color: rgba(56, 189, 248, 0.25);
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
}

.prompt-text-box {
    background-color: rgba(0, 0, 0, 0.25);
    border-radius: 8px;
    padding: 10px 12px;
    border: 1px solid rgba(255, 255, 255, 0.04);
    color: #f1f5f9;
}

.badge-timestamp {
    background-color: rgba(255, 255, 255, 0.06);
    color: #94a3b8;
    font-size: 10px;
    font-weight: 600;
    border-radius: 6px;
    padding: 3px 8px;
}

.badge-wpm {
    background-color: rgba(250, 204, 21, 0.12);
    color: #fde047;
    font-size: 10px;
    font-weight: 700;
    border-radius: 6px;
    padding: 3px 8px;
    border: 1px solid rgba(250, 204, 21, 0.25);
}

.badge-words {
    background-color: rgba(255, 255, 255, 0.05);
    color: #cbd5e1;
    font-size: 10px;
    border-radius: 6px;
    padding: 3px 8px;
}

/* Buttons */
.btn-arm-action {
    background: linear-gradient(180deg, #0071e3 0%, #0056b3 100%);
    color: #ffffff;
    font-size: 11.5px;
    font-weight: 600;
    border-radius: 8px;
    padding: 6px 14px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    box-shadow: 0 2px 8px rgba(0, 113, 227, 0.35);
    transition: all 150ms ease;
}

.btn-arm-action:hover {
    background: linear-gradient(180deg, #0077ed 0%, #0060c4 100%);
    box-shadow: 0 3px 10px rgba(0, 113, 227, 0.45);
}

.btn-arm-action.armed {
    background: linear-gradient(180deg, #30d158 0%, #28cd41 100%);
    border-color: rgba(48, 209, 88, 0.4);
    box-shadow: 0 0 12px rgba(48, 209, 88, 0.45);
}

.btn-secondary {
    background-color: rgba(255, 255, 255, 0.06);
    color: #cbd5e1;
    font-size: 11px;
    font-weight: 500;
    border-radius: 8px;
    padding: 5px 12px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.btn-secondary:hover {
    background-color: rgba(255, 255, 255, 0.12);
    color: #ffffff;
}

.badge-pill-header {
    background-color: rgba(255, 255, 255, 0.06);
    color: #94a3b8;
    font-size: 10px;
    font-weight: 600;
    border-radius: 10px;
    padding: 3px 9px;
    border: 1px solid rgba(255, 255, 255, 0.06);
}

.btn-theme-toggle {
    background-color: rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 3px 8px;
    border: 1px solid rgba(255, 255, 255, 0.10);
    transition: all 180ms ease;
}

.btn-theme-toggle:hover {
    background-color: rgba(255, 255, 255, 0.16);
    box-shadow: 0 0 8px rgba(255, 255, 255, 0.2);
}

/* Clean Scrollbar */
scrollbar {
    background: transparent;
    border: none;
}
scrollbar slider {
    background: rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    min-width: 5px;
}
scrollbar slider:hover {
    background: rgba(255, 255, 255, 0.25);
}

.about-item-title {
    font-size: 11.5px;
    font-weight: 700;
    color: #f8fafc;
}

.about-item-desc {
    font-size: 10.5px;
    color: #94a3b8;
}

.shortcut-name {
    font-size: 11.5px;
    font-weight: 700;
    color: #f8fafc;
}

.shortcut-desc {
    font-size: 10.5px;
    color: #94a3b8;
}

.prompt-text {
    font-size: 11px;
    color: #f1f5f9;
}

.empty-history-lbl {
    font-size: 11px;
    font-style: italic;
    color: #64748b;
}

.meta-footer-lbl {
    font-size: 9.5px;
    color: #64748b;
}
"""

CSS_DATA_LIGHT = """
/* ==========================================================================
   Antigravity Voice — macOS Sequoia Light Mode Theme
   ========================================================================== */

* {
    all: unset;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Ubuntu", sans-serif;
    color: #1e293b;
}

window.obsidian-window {
    background-color: transparent;
}

.glass-surface {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(241, 245, 249, 0.98) 100%);
    border-radius: 16px;
    border: 1px solid rgba(0, 0, 0, 0.10);
}

/* Header Bar & Traffic Lights */
.header-bar {
    padding: 12px 18px;
    border-bottom: 1px solid rgba(0, 0, 0, 0.07);
}

.traffic-light {
    border-radius: 6px;
    min-width: 12px;
    min-height: 12px;
    padding: 0;
    margin: 0;
}
.traffic-close {
    background-color: #ff5f56;
    border: 1px solid #e0443e;
}
.traffic-close:hover {
    background-color: #ff3b30;
    box-shadow: 0 0 6px rgba(255, 59, 48, 0.6);
}
.traffic-min {
    background-color: #ffbd2e;
    border: 1px solid #dea123;
}
.traffic-min:hover {
    background-color: #ffaa00;
    box-shadow: 0 0 6px rgba(255, 170, 0, 0.6);
}
.traffic-max {
    background-color: #27c93f;
    border: 1px solid #1aab29;
}
.traffic-max:hover {
    background-color: #24b839;
    box-shadow: 0 0 6px rgba(39, 201, 63, 0.6);
}

/* Apple Segmented Pill Controller */
.segmented-control {
    background-color: rgba(0, 0, 0, 0.06);
    border-radius: 18px;
    padding: 3px;
    border: 1px solid rgba(0, 0, 0, 0.08);
}

.segment-btn {
    padding: 5px 16px;
    border-radius: 15px;
    font-size: 12px;
    font-weight: 500;
    color: #64748b;
    background: transparent;
    transition: all 180ms ease;
}

.segment-btn:hover {
    color: #0f172a;
    background-color: rgba(0, 0, 0, 0.04);
}

.segment-btn.active {
    background: #ffffff;
    color: #0f172a;
    font-weight: 600;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
    border: 1px solid rgba(0, 0, 0, 0.06);
}

/* Micro Headers */
.micro-header {
    font-size: 10.5px;
    font-weight: 700;
    color: #64748b;
    margin-top: 14px;
    margin-bottom: 6px;
    margin-left: 4px;
}

/* Inset Grouped Settings Cards */
.settings-group {
    background-color: rgba(255, 255, 255, 0.88);
    border-radius: 12px;
    border: 1px solid rgba(0, 0, 0, 0.08);
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
    padding: 2px 0;
    margin-bottom: 12px;
}

.settings-row {
    padding: 11px 16px;
    min-height: 42px;
    border-bottom: 1px solid rgba(0, 0, 0, 0.05);
}
.settings-row:last-child {
    border-bottom: none;
}

.setting-title {
    font-size: 13px;
    font-weight: 500;
    color: #0f172a;
}

.setting-description {
    font-size: 11px;
    color: #64748b;
}

/* Apple iOS/macOS Toggle Switches */
switch {
    font-size: 0px;
    color: transparent;
    background-color: rgba(0, 0, 0, 0.12);
    border-radius: 14px;
    min-width: 44px;
    min-height: 24px;
    border: 1px solid rgba(0, 0, 0, 0.08);
    transition: all 200ms ease;
    box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.12);
}

switch label {
    opacity: 0;
    font-size: 0px;
    color: transparent;
}

switch:checked {
    background: linear-gradient(180deg, #34c759 0%, #28cd41 100%);
    border: 1px solid rgba(40, 205, 65, 0.5);
    box-shadow: 0 0 10px rgba(52, 199, 89, 0.35);
}

switch slider {
    background: #ffffff;
    border-radius: 10px;
    min-width: 20px;
    min-height: 20px;
    margin: 2px;
    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.25);
}

/* Radio Buttons */
radiobutton {
    padding: 6px 4px;
    font-size: 12px;
    color: #334155;
}
radiobutton:hover {
    color: #0f172a;
}
radiobutton radio {
    min-width: 16px;
    min-height: 16px;
    margin-right: 8px;
    border-radius: 9px;
    border: 1.5px solid rgba(0, 0, 0, 0.35);
    background-color: rgba(0, 0, 0, 0.05);
}
radiobutton radio:checked {
    border-color: #0284c7;
    background-color: #0284c7;
}

/* Precision Range Sliders */
scale {
    min-height: 24px;
    min-width: 140px;
}

scale trough {
    min-height: 4px;
    border-radius: 2px;
    background-color: rgba(0, 0, 0, 0.08);
    border: none;
}

scale highlight {
    min-height: 4px;
    border-radius: 2px;
    background: linear-gradient(90deg, #0071e3 0%, #38bdf8 100%);
}

scale slider {
    min-width: 16px;
    min-height: 16px;
    border-radius: 8px;
    background: #ffffff;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25);
    margin: -6px 0;
}

scale slider:hover {
    box-shadow: 0 0 0 4px rgba(0, 113, 227, 0.20), 0 2px 6px rgba(0, 0, 0, 0.3);
}

.scale-val-label {
    font-size: 9.5px;
    color: #64748b;
}

/* Search Entry */
entry.search-entry {
    background-color: rgba(0, 0, 0, 0.04);
    border-radius: 10px;
    border: 1px solid rgba(0, 0, 0, 0.08);
    padding: 7px 12px;
    color: #0f172a;
    font-size: 12px;
}
entry.search-entry:focus {
    border-color: rgba(0, 113, 227, 0.5);
    background-color: #ffffff;
    box-shadow: 0 0 8px rgba(0, 113, 227, 0.2);
}

/* Raycast / Apple Notes Prompt Cards */
.history-card {
    background-color: rgba(255, 255, 255, 0.88);
    border-radius: 12px;
    border: 1px solid rgba(0, 0, 0, 0.08);
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
    padding: 14px 16px;
    margin-bottom: 10px;
    transition: all 180ms ease;
}

.history-card:hover {
    background-color: #ffffff;
    border-color: rgba(0, 113, 227, 0.3);
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.08);
}

.prompt-text-box {
    background-color: rgba(0, 0, 0, 0.03);
    border-radius: 8px;
    padding: 10px 12px;
    border: 1px solid rgba(0, 0, 0, 0.05);
    color: #1e293b;
}

.badge-timestamp {
    background-color: rgba(0, 0, 0, 0.05);
    color: #64748b;
    font-size: 10px;
    font-weight: 600;
    border-radius: 6px;
    padding: 3px 8px;
}

.badge-wpm {
    background-color: rgba(245, 158, 11, 0.12);
    color: #b45309;
    font-size: 10px;
    font-weight: 700;
    border-radius: 6px;
    padding: 3px 8px;
    border: 1px solid rgba(245, 158, 11, 0.25);
}

.badge-words {
    background-color: rgba(0, 0, 0, 0.05);
    color: #475569;
    font-size: 10px;
    border-radius: 6px;
    padding: 3px 8px;
}

/* Buttons */
.btn-arm-action {
    background: linear-gradient(180deg, #0071e3 0%, #0056b3 100%);
    color: #ffffff;
    font-size: 11.5px;
    font-weight: 600;
    border-radius: 8px;
    padding: 6px 14px;
    border: 1px solid rgba(0, 113, 227, 0.3);
    box-shadow: 0 2px 6px rgba(0, 113, 227, 0.25);
    transition: all 150ms ease;
}

.btn-arm-action:hover {
    background: linear-gradient(180deg, #0077ed 0%, #0060c4 100%);
    box-shadow: 0 3px 8px rgba(0, 113, 227, 0.35);
}

.btn-arm-action.armed {
    background: linear-gradient(180deg, #34c759 0%, #28cd41 100%);
    border-color: rgba(40, 205, 65, 0.4);
    box-shadow: 0 0 10px rgba(52, 199, 89, 0.35);
}

.btn-secondary {
    background-color: rgba(0, 0, 0, 0.05);
    color: #334155;
    font-size: 11px;
    font-weight: 500;
    border-radius: 8px;
    padding: 5px 12px;
    border: 1px solid rgba(0, 0, 0, 0.08);
}

.btn-secondary:hover {
    background-color: rgba(0, 0, 0, 0.09);
    color: #0f172a;
}

.badge-pill-header {
    background-color: rgba(0, 0, 0, 0.05);
    color: #64748b;
    font-size: 10px;
    font-weight: 600;
    border-radius: 10px;
    padding: 3px 9px;
    border: 1px solid rgba(0, 0, 0, 0.06);
}

.btn-theme-toggle {
    background-color: rgba(0, 0, 0, 0.06);
    border-radius: 14px;
    padding: 3px 8px;
    border: 1px solid rgba(0, 0, 0, 0.08);
    transition: all 180ms ease;
}

.btn-theme-toggle:hover {
    background-color: rgba(0, 0, 0, 0.12);
    box-shadow: 0 0 8px rgba(0, 0, 0, 0.1);
}

/* Clean Scrollbar */
scrollbar {
    background: transparent;
    border: none;
}
scrollbar slider {
    background: rgba(0, 0, 0, 0.14);
    border-radius: 8px;
    min-width: 5px;
}
scrollbar slider:hover {
    background: rgba(0, 0, 0, 0.28);
}

.about-item-title {
    font-size: 11.5px;
    font-weight: 700;
    color: #0f172a;
}

.about-item-desc {
    font-size: 10.5px;
    color: #475569;
}

.shortcut-name {
    font-size: 11.5px;
    font-weight: 700;
    color: #0f172a;
}

.shortcut-desc {
    font-size: 10.5px;
    color: #475569;
}

.prompt-text {
    font-size: 11px;
    color: #0f172a;
}

.empty-history-lbl {
    font-size: 11px;
    font-style: italic;
    color: #475569;
}

.meta-footer-lbl {
    font-size: 9.5px;
    color: #475569;
}
"""

class SettingsAndAboutWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)

        self.set_title("Antigravity Voice · Preferences & Dashboard")
        self.set_default_size(720, 560)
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
        css = CSS_DATA_LIGHT if self.theme_mode == "light" else CSS_DATA_DARK
        if self.css_provider:
            self.css_provider.load_from_data(css.encode("utf-8"))
        self._update_theme_button_ui()
        if hasattr(self, "lbl_app_title"):
            if self.theme_mode == "light":
                self.lbl_app_title.set_markup("<span font='Ubuntu Bold 11.5' foreground='#0f172a'>Antigravity Voice</span>")
                self.right_pill.set_markup("<span font='Ubuntu 9.5' foreground='#475569'>v2.0 · Offline</span>")
            else:
                self.lbl_app_title.set_markup("<span font='Ubuntu Bold 11.5' foreground='#f8fafc'>Antigravity Voice</span>")
                self.right_pill.set_markup("<span font='Ubuntu 9.5' foreground='#64748b'>v2.0 · Offline</span>")
        if hasattr(self, "about_hero_lbl"):
            if self.theme_mode == "light":
                self.about_hero_lbl.set_markup(
                    "<span font='Ubuntu Bold 15' foreground='#0284c7'>Antigravity Voice Dictation Engine</span>\n"
                    "<span font='Ubuntu 11' foreground='#475569'>Global background daemon, hardware-synchronized STT bridge &amp; Dynamic Island HUD for Antigravity CLI.</span>"
                )
            else:
                self.about_hero_lbl.set_markup(
                    "<span font='Ubuntu Bold 15' foreground='#38bdf8'>Antigravity Voice Dictation Engine</span>\n"
                    "<span font='Ubuntu 11' foreground='#94a3b8'>Global background daemon, hardware-synchronized STT bridge &amp; Dynamic Island HUD for Antigravity CLI.</span>"
                )
        self.queue_draw()

    def _update_theme_button_ui(self):
        if not hasattr(self, "lbl_theme_icon"):
            return
        if self.theme_mode == "light":
            self.btn_theme.set_tooltip_text("Switch to Dark Mode (Moon)")
            self.lbl_theme_icon.set_markup("<span font='12'>🌙</span>")
        else:
            self.btn_theme.set_tooltip_text("Switch to Light Mode (Sun)")
            self.lbl_theme_icon.set_markup("<span font='12'>☀️</span>")

    def _on_toggle_theme(self, widget):
        self.theme_mode = "light" if self.theme_mode == "dark" else "dark"
        self._apply_theme()
        if hasattr(self, "cards_box"):
            self._refresh_history_cards()
        self._trigger_auto_save()

    def _on_draw_glass_backdrop(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        radius = 16.0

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
        if event.button == 1 and event.y < 50:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def _build_layout(self):
        self.root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.root_box.get_style_context().add_class("glass-surface")
        self.add(self.root_box)

        # 1. Custom macOS Header Bar: Traffic Lights + App Title + Segmented Pill + Theme Button
        header_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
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
            for sym, cb in [
                ("−", lambda w: self.iconify()),
                ("□", lambda w: self.unmaximize() if self.is_maximized() else self.maximize()),
                ("×", lambda w: self.destroy()),
            ]:
                b = Gtk.Button(label=sym)
                b.set_relief(Gtk.ReliefStyle.NONE)
                b.set_size_request(28, 24)
                b.connect("clicked", cb)
                ctrl_box.pack_start(b, False, False, 0)

        # App Title
        self.lbl_app_title = Gtk.Label()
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
        tabs = [("⚙️ Settings", 0), ("📜 Recent Prompts", 1), ("ℹ️ About", 2)]
        for label, idx in tabs:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("segment-btn")
            if idx == 0:
                btn.get_style_context().add_class("active")
            btn.connect("clicked", self._on_segment_tab_clicked, idx)
            self.segmented_ctrl.pack_start(btn, False, False, 0)
            self.tab_buttons.append(btn)

        # 2. Main Stack Container
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(180)
        self.root_box.pack_start(self.stack, True, True, 0)

        self.page_settings = self._build_settings_page()
        self.page_history = self._build_history_page()
        self.page_about = self._build_about_page()

        self.stack.add_named(self.page_settings, "settings")
        self.stack.add_named(self.page_history, "history")
        self.stack.add_named(self.page_about, "about")

        self._apply_theme()

    def _on_segment_tab_clicked(self, widget, page_index):
        for btn in self.tab_buttons:
            btn.get_style_context().remove_class("active")
        widget.get_style_context().add_class("active")

        pages = ["settings", "history", "about"]
        self.stack.set_visible_child_name(pages[page_index])
        if page_index == 1:
            self._refresh_history_cards()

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
            "Sound Effect Volume",
            "Acoustic feedback clicks, chimes, and arming tones",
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
            "Clipboard Restore Safety Countdown",
            "Duration before the original clipboard buffer is seamlessly restored",
            5, 30, 1,
            self.config_data.get("safety_countdown_seconds", 10),
            unit="s"
        )
        group2.pack_start(row_cd, False, False, 0)

        # WPM Speed Switch
        row_wpm, self.sw_wpm = self._create_switch_row(
            "Live WPM Telemetry & Achievements",
            "Display speaking velocity and historical running benchmark",
            self.config_data.get("enable_wpm_achievement", True)
        )
        group2.pack_start(row_wpm, False, False, 0)

        # Real-Time Direct Typing Switch
        row_realtime, self.sw_realtime = self._create_switch_row(
            "Real-Time Direct Typing",
            "Stream recognized speech live directly into the active window (Trigger via [Control + Alt])",
            self.config_data.get("enable_realtime_typing", False)
        )
        group2.pack_start(row_realtime, False, False, 0)

        # Cinematic Screen Dimming Focus Mode
        row_dim = self._create_dimming_radio_group(
            self.config_data.get("enable_cinematic_dimming", True),
            self.config_data.get("dimmer_opacity_percent", 98)
        )
        group2.pack_start(row_dim, False, False, 0)

        # Section 3: History & Persistence
        lbl3 = Gtk.Label(label="History Retention")
        lbl3.get_style_context().add_class("micro-header")
        lbl3.set_xalign(0.0)
        content.pack_start(lbl3, False, False, 6)

        group3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        group3.get_style_context().add_class("settings-group")
        content.pack_start(group3, False, False, 0)

        row_max, self.scale_max_p = self._create_scale_row(
            "Recent Prompts Capacity",
            "Number of rolling dictation prompts retained in recall stream",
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
        s_lbl.set_xalign(0.0)
        text_vbox.pack_start(s_lbl, False, False, 0)

        row.pack_start(text_vbox, True, True, 0)

        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda w, p: self._trigger_auto_save())
        row.pack_end(sw, False, False, 0)
        return row, sw

    def _create_dimming_radio_group(self, is_active: bool, opacity_val: int = 98):
        """Creates Apple-style radio option group for Focus Dimmer vs Permanently Transparent mode, with an inner opacity slider."""
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        row.get_style_context().add_class("settings-row")

        text_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t_lbl = Gtk.Label(label="Screen Dimming Mode")
        t_lbl.get_style_context().add_class("setting-title")
        t_lbl.set_xalign(0.0)
        text_vbox.pack_start(t_lbl, False, False, 0)

        s_lbl = Gtk.Label(label="Control fullscreen background dimming and transparency during voice dictation")
        s_lbl.get_style_context().add_class("setting-description")
        s_lbl.set_xalign(0.0)
        text_vbox.pack_start(s_lbl, False, False, 0)
        row.pack_start(text_vbox, False, False, 0)

        radios_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        radios_vbox.set_margin_left(6)
        radios_vbox.set_margin_top(4)

        self.radio_dim_active = Gtk.RadioButton.new_with_label(
            None,
            "Active Focus Dimmer (Dark Screen with Elemental Animations) — Default"
        )
        self.radio_dim_active.set_active(is_active)
        radios_vbox.pack_start(self.radio_dim_active, False, False, 0)

        # Inner Opacity Slider directly nested under the Active Focus Dimmer option
        slider_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        slider_vbox.set_margin_left(24)
        slider_vbox.set_margin_top(2)
        slider_vbox.set_margin_bottom(6)

        slider_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sl_lbl = Gtk.Label(label="Background Darkness Opacity")
        sl_lbl.get_style_context().add_class("setting-description")
        sl_lbl.set_xalign(0.0)
        slider_hdr.pack_start(sl_lbl, True, True, 0)

        self.lbl_dim_opacity_val = Gtk.Label(label=f"{int(opacity_val)}%")
        self.lbl_dim_opacity_val.get_style_context().add_class("scale-val-label")
        self.lbl_dim_opacity_val.set_width_chars(5)
        slider_hdr.pack_end(self.lbl_dim_opacity_val, False, False, 0)
        slider_vbox.pack_start(slider_hdr, False, False, 0)

        self.scale_dim_opacity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, 100, 1)
        self.scale_dim_opacity.set_value(opacity_val)
        self.scale_dim_opacity.set_draw_value(False)
        self.scale_dim_opacity.connect("value-changed", self._on_dim_opacity_changed)
        slider_vbox.pack_start(self.scale_dim_opacity, False, False, 0)

        self.dim_slider_box = slider_vbox
        self.dim_slider_box.set_sensitive(is_active)
        radios_vbox.pack_start(slider_vbox, False, False, 0)

        self.radio_dim_disabled = Gtk.RadioButton.new_with_label_from_widget(
            self.radio_dim_active,
            "Permanently Transparent (Always Show Desktop Background, No Black Screen)"
        )
        self.radio_dim_disabled.set_active(not is_active)
        radios_vbox.pack_start(self.radio_dim_disabled, False, False, 0)

        self.radio_dim_active.connect("toggled", self._on_dim_radio_toggled)
        self.radio_dim_disabled.connect("toggled", self._on_dim_radio_toggled)

        row.pack_start(radios_vbox, False, False, 0)
        return row

    def _on_dim_radio_toggled(self, widget):
        is_active = self.radio_dim_active.get_active()
        if hasattr(self, "dim_slider_box"):
            self.dim_slider_box.set_sensitive(is_active)
        if widget.get_active():
            self._trigger_auto_save()

    def _on_dim_opacity_changed(self, scale):
        val = int(scale.get_value())
        if hasattr(self, "lbl_dim_opacity_val"):
            self.lbl_dim_opacity_val.set_text(f"{val}%")
        if self._scale_debounce_id:
            GLib.source_remove(self._scale_debounce_id)
        self._scale_debounce_id = GLib.timeout_add(300, self._debounced_scale_save)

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
        if hasattr(self, "radio_dim_active"):
            self.config_data["enable_cinematic_dimming"] = self.radio_dim_active.get_active()
        elif hasattr(self, "sw_dim"):
            self.config_data["enable_cinematic_dimming"] = self.sw_dim.get_active()
        if hasattr(self, "scale_dim_opacity"):
            self.config_data["dimmer_opacity_percent"] = int(self.scale_dim_opacity.get_value())
        self.config_data["max_saved_prompts"] = int(self.scale_max_p.get_value())
        self.config_data["theme_mode"] = self.theme_mode

        success = save_config(self.config_data)

        color = "#10b981" if self.theme_mode == "light" else "#34d399"
        if success:
            self.lbl_save_status.set_markup(f"<span foreground='{color}' font='Ubuntu Bold 10'>✓ Saved</span>")
        else:
            self.lbl_save_status.set_markup("<span foreground='#f87171' font='Ubuntu Bold 10'>✗ Error saving config</span>")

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

        h_title = Gtk.Label(label="RECENT PROMPTS")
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
            empty_lbl.set_markup(f"<span font='Ubuntu 11' foreground='#64748b'><i>{msg}</i></span>")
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
        btn_arm = Gtk.Button(label="⚡ Copy & Arm (10s)")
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

        self.about_hero_lbl = Gtk.Label()
        self.about_hero_lbl.set_xalign(0.0)
        hero_card.pack_start(self.about_hero_lbl, False, False, 0)

        # 2. Section Header: HOW IT WORKS
        h_arch = Gtk.Label(label="WHY IT FEELS EASY")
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
            ("Private & local history", "Recent prompts stay strictly on your own computer inside your user config folder."),
            ("Safe cancel anytime", "Press Escape to stop without pasting; your words stay saved in Recent Prompts.")
        ]

        for title, desc in features:
            item_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            lbl_title = Gtk.Label(label=f"• {title}")
            lbl_title.get_style_context().add_class("about-item-title")
            lbl_title.set_xalign(0.0)
            item_box.pack_start(lbl_title, False, False, 0)

            lbl_desc = Gtk.Label(label=desc)
            lbl_desc.get_style_context().add_class("about-item-desc")
            lbl_desc.set_line_wrap(True)
            lbl_desc.set_xalign(0.0)
            lbl_desc.set_margin_start(12)
            item_box.pack_start(lbl_desc, False, False, 0)

            arch_card.pack_start(item_box, False, False, 2)

        # 3. Section Header: GLOBAL SHORTCUTS
        h_keys = Gtk.Label(label="GLOBAL SHORTCUTS REFERENCE")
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
            lbl_combo.get_style_context().add_class("badge-timestamp")
            lbl_combo.set_valign(Gtk.Align.CENTER)
            row.pack_start(lbl_combo, False, False, 0)

            text_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t_lbl = Gtk.Label(label=name)
            t_lbl.get_style_context().add_class("shortcut-name")
            t_lbl.set_xalign(0.0)
            text_vbox.pack_start(t_lbl, False, False, 0)

            d_lbl = Gtk.Label(label=desc)
            d_lbl.get_style_context().add_class("shortcut-desc")
            d_lbl.set_xalign(0.0)
            text_vbox.pack_start(d_lbl, False, False, 0)

            row.pack_start(text_vbox, True, True, 4)
            keys_card.pack_start(row, False, False, 0)

        # 4. Runtime & Config Info Card
        meta_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        meta_box.set_margin_top(4)

        cfg_lbl = Gtk.Label(label=f"Config: {USER_CONFIG_DIR}")
        cfg_lbl.get_style_context().add_class("meta-footer-lbl")
        meta_box.pack_start(cfg_lbl, False, False, 0)

        meta_box.pack_start(Gtk.Box(), True, True, 0)

        daemon_lbl = Gtk.Label(label="Service: antigravity_voice.service (Active)")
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
