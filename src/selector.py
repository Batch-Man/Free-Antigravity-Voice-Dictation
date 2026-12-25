#!/usr/bin/env python3
"""
Quick Recall Selector for Antigravity Voice Dictation.
Designed following Apple Human Interface Guidelines & macOS Spotlight / Raycast aesthetics.
Triggered via [Right Shift + Right Alt] or '--recall'.

Features:
- macOS frosted glass card (rgba(13, 17, 23, 0.95)) with 14px rounded curvature.
- Keycap micro-badges [1] to [5] with active Apple Accent Blue illumination.
- Instant 1-key activation (keys 1-5, Numpad 1-5), Arrow navigation + Enter, or Mouse click.
- Safe focus management with instant clean dismissal on Esc.
"""

import sys
import os
import time
from typing import List, Dict, Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib
import cairo

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from prompt_history import PromptHistoryManager

class QuickRecallSelector(Gtk.Window):
    def __init__(self, prompts: List[Dict]):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)

        self.prompts = prompts
        self.selected_index = 0
        self.chosen_prompt: Optional[str] = None
        self.map_time = time.time()

        self.set_title("Quick Recall")
        self.set_default_size(540, -1)
        self.set_keep_above(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.connect("draw", self.on_draw_background)
        self.connect("key-press-event", self.on_key_press)
        self.connect("focus-out-event", self.on_focus_out)

        self._build_ui()

    def on_focus_out(self, widget, event):
        # Ignore spurious focus-out events immediately on mapping
        if time.time() - self.map_time > 0.45:
            self.quit_without_selection()
        return False

    def _build_ui(self):
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        main_box.set_margin_top(16)
        main_box.set_margin_bottom(16)
        main_box.set_margin_start(18)
        main_box.set_margin_end(18)
        self.add(main_box)

        # 1. Header Bar (Spotlight Style)
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        main_box.pack_start(header_box, False, False, 0)

        title_lbl = Gtk.Label()
        title_lbl.set_markup("<span font='Ubuntu Bold 12.5' foreground='#38bdf8'>⚡ Quick Recall</span>")
        header_box.pack_start(title_lbl, False, False, 0)

        badge_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        hotkey_badge = Gtk.Label()
        hotkey_badge.set_markup("<span font='Ubuntu Bold 9' background='#1e293b' foreground='#94a3b8'>  R-Shift + R-Alt  </span>")
        header_box.pack_start(hotkey_badge, False, False, 0)

        header_box.pack_start(Gtk.Box(), True, True, 0)

        hint_lbl = Gtk.Label()
        hint_lbl.set_markup("<span font='Ubuntu 9' foreground='#64748b'>[1–5] Select  ·  [↑/↓] Navigate  ·  [Esc] Cancel</span>")
        header_box.pack_end(hint_lbl, False, False, 0)

        # Hairline divider
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        main_box.pack_start(sep, False, False, 1)

        # 2. Prompts List
        self.rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        main_box.pack_start(self.rows_box, True, True, 0)

        self.row_widgets = []
        self.badge_labels = []

        if not self.prompts:
            empty_lbl = Gtk.Label()
            empty_lbl.set_markup("<span font='Ubuntu 11' foreground='#64748b'><i>No recent dictation prompts found.</i></span>")
            empty_lbl.set_margin_top(24)
            empty_lbl.set_margin_bottom(24)
            self.rows_box.pack_start(empty_lbl, True, True, 0)
            return

        for idx, item in enumerate(self.prompts):
            key_num = idx + 1
            row_box, badge_lbl = self._create_row_widget(item, key_num, idx)
            self.rows_box.pack_start(row_box, False, False, 0)
            self.row_widgets.append(row_box)
            self.badge_labels.append(badge_lbl)

        self._update_highlight()

    def _create_row_widget(self, item: Dict, key_num: int, list_idx: int) -> tuple:
        ev_box = Gtk.EventBox()
        ev_box.set_visible_window(True)
        ev_box.connect("button-press-event", lambda w, e, i=list_idx: self.select_and_quit(i))
        ev_box.connect("enter-notify-event", lambda w, e, i=list_idx: self.hover_row(i))

        content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        content_box.set_margin_top(8)
        content_box.set_margin_bottom(8)
        content_box.set_margin_start(12)
        content_box.set_margin_end(12)
        ev_box.add(content_box)

        # Keycap micro-badge [1-5]
        badge_lbl = Gtk.Label()
        badge_lbl.set_markup(f"<span font='Ubuntu Bold 10' background='#1e293b' foreground='#94a3b8'>  {key_num}  </span>")
        content_box.pack_start(badge_lbl, False, False, 0)

        # Body: Meta row + Text preview
        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        content_box.pack_start(body_box, True, True, 0)

        meta_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        body_box.pack_start(meta_box, False, False, 0)

        ts = item.get("timestamp", "")
        ts_short = ts.split(" ")[-1] if " " in ts else ts
        ts_lbl = Gtk.Label()
        ts_lbl.set_markup(f"<span font='Ubuntu 9' foreground='#64748b'>🕒 {ts_short}</span>")
        meta_box.pack_start(ts_lbl, False, False, 0)

        wpm = item.get("wpm", 0)
        if wpm > 0:
            wpm_lbl = Gtk.Label()
            wpm_lbl.set_markup(f"<span font='Ubuntu Bold 9' foreground='#fde047'>⚡ {wpm} WPM</span>")
            meta_box.pack_start(wpm_lbl, False, False, 0)

        wc = item.get("word_count", 0)
        if wc > 0:
            wc_lbl = Gtk.Label()
            wc_lbl.set_markup(f"<span font='Ubuntu 9' foreground='#64748b'>📝 {wc} words</span>")
            meta_box.pack_start(wc_lbl, False, False, 0)

        # Clean text preview
        raw_text = item.get("text", "").strip().replace("\n", " ")
        if len(raw_text) > 130:
            raw_text = raw_text[:127] + "…"

        txt_lbl = Gtk.Label()
        txt_lbl.set_line_wrap(True)
        txt_lbl.set_max_width_chars(62)
        txt_lbl.set_xalign(0.0)
        txt_lbl.set_markup(f"<span font='Ubuntu 11.5' foreground='#f8fafc'>{GLib.markup_escape_text(raw_text)}</span>")
        body_box.pack_start(txt_lbl, False, False, 0)

        return ev_box, badge_lbl

    def hover_row(self, idx: int):
        self.selected_index = idx
        self._update_highlight()

    def _update_highlight(self):
        for idx, row in enumerate(self.row_widgets):
            key_num = idx + 1
            badge_lbl = self.badge_labels[idx]
            if idx == self.selected_index:
                row.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0.08, 0.16, 0.28, 0.95))
                badge_lbl.set_markup(f"<span font='Ubuntu Bold 10' background='#0284c7' foreground='#ffffff'>  {key_num}  </span>")
            else:
                row.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0.05, 0.07, 0.10, 0.50))
                badge_lbl.set_markup(f"<span font='Ubuntu Bold 10' background='#1e293b' foreground='#94a3b8'>  {key_num}  </span>")

    def on_draw_background(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        radius = 14.0

        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        # Rounded rectangle outline (14px radius)
        cr.new_sub_path()
        cr.arc(w - radius, radius, radius, -1.5707963, 0)
        cr.arc(w - radius, h - radius, radius, 0, 1.5707963)
        cr.arc(radius, h - radius, radius, 1.5707963, 3.1415926)
        cr.arc(radius, radius, radius, 3.1415926, 4.7123889)
        cr.close_path()

        # macOS Dark Glass Fill (rgba(13, 17, 23, 0.95))
        glass_pat = cairo.LinearGradient(0, 0, 0, h)
        glass_pat.add_color_stop_rgba(0.0, 0.06, 0.08, 0.11, 0.96)
        glass_pat.add_color_stop_rgba(1.0, 0.03, 0.04, 0.06, 0.98)
        cr.set_source(glass_pat)
        cr.fill_preserve()

        # Frosted Hairline Border
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.12)
        cr.set_line_width(1.0)
        cr.stroke()

        return False

    def on_key_press(self, widget, event):
        keyval = event.keyval
        # Numbers 1-5
        if Gdk.KEY_1 <= keyval <= Gdk.KEY_5:
            idx = keyval - Gdk.KEY_1
            if idx < len(self.prompts):
                self.select_and_quit(idx)
            return True
        elif keyval in (Gdk.KEY_KP_1, Gdk.KEY_KP_2, Gdk.KEY_KP_3, Gdk.KEY_KP_4, Gdk.KEY_KP_5):
            idx = keyval - Gdk.KEY_KP_1
            if idx < len(self.prompts):
                self.select_and_quit(idx)
            return True
        elif keyval == Gdk.KEY_Escape:
            self.quit_without_selection()
            return True
        elif keyval in (Gdk.KEY_Up, Gdk.KEY_k):
            if self.prompts:
                self.selected_index = (self.selected_index - 1) % len(self.prompts)
                self._update_highlight()
            return True
        elif keyval in (Gdk.KEY_Down, Gdk.KEY_j):
            if self.prompts:
                self.selected_index = (self.selected_index + 1) % len(self.prompts)
                self._update_highlight()
            return True
        elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            if self.prompts and 0 <= self.selected_index < len(self.prompts):
                self.select_and_quit(self.selected_index)
            return True
        return False

    def select_and_quit(self, index: int):
        if 0 <= index < len(self.prompts):
            self.chosen_prompt = self.prompts[index].get("text", "")
        self.destroy()
        Gtk.main_quit()

    def quit_without_selection(self):
        self.chosen_prompt = None
        self.destroy()
        Gtk.main_quit()

def prompt_selector_popup() -> Optional[str]:
    """Displays selector popup and synchronously returns the chosen text, or None."""
    mgr = PromptHistoryManager()
    raw_prompts = mgr.load_prompts()
    if not raw_prompts:
        return None

    # Reverse so newest prompt is [1]
    rev_prompts = list(reversed(raw_prompts))[:5]

    win = QuickRecallSelector(rev_prompts)
    win.show_all()
    Gtk.main()
    return win.chosen_prompt

if __name__ == "__main__":
    sel = prompt_selector_popup()
    if sel:
        print(sel)
    else:
        sys.exit(1)
