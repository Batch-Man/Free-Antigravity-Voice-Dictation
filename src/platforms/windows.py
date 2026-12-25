#!/usr/bin/env python3
"""
Windows Platform Adapter for Antigravity Voice Dictation.
Utilizes standard Windows Win32 APIs via ctypes and PowerShell for zero-dependency portability.
"""

import sys
import os
import time
import subprocess
from typing import Optional, List, Any, Tuple
from .base import PlatformAdapter

class WindowsAdapter(PlatformAdapter):
    """Windows 10/11 implementation using ctypes (user32.dll) and PowerShell Audio APIs."""

    def __init__(self, antigravity_window_class: str = "antigravity.Antigravity"):
        self.antigravity_class = antigravity_window_class
        self._user32 = None
        if sys.platform == "win32":
            import ctypes
            self._user32 = ctypes.windll.user32

    def _get_window_handles(self) -> List[Tuple[int, str, str]]:
        """Returns list of (hwnd, title, class_name) for all top-level windows."""
        if not self._user32:
            return []
        import ctypes
        results = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
        def enum_windows_proc(hwnd, lParam):
            if self._user32.IsWindowVisible(hwnd):
                length = self._user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    self._user32.GetWindowTextW(hwnd, buff, length + 1)
                    class_buff = ctypes.create_unicode_buffer(256)
                    self._user32.GetClassNameW(hwnd, class_buff, 256)
                    results.append((hwnd, buff.value, class_buff.value))
            return True

        self._user32.EnumWindows(enum_windows_proc, 0)
        return results

    def ensure_antigravity_focused(self) -> bool:
        if not self._user32:
            return False
        import ctypes
        windows = self._get_window_handles()
        target_hwnd = None
        for hwnd, title, class_name in windows:
            if "antigravity" in title.lower() or "antigravity" in class_name.lower():
                target_hwnd = hwnd
                break

        if not target_hwnd:
            return False

        # Restore if minimized (SW_RESTORE = 9)
        self._user32.ShowWindow(target_hwnd, 9)
        self._user32.SetForegroundWindow(target_hwnd)
        time.sleep(0.05)
        return True

    def ensure_stt_window_focused(self, url: str, title_keywords: List[str], browser_cmd: str, profile: str) -> Tuple[Optional[Any], bool]:
        if not self._user32:
            return None, False

        def _find():
            for hwnd, title, _ in self._get_window_handles():
                title_lower = title.lower()
                if all(kw.lower() in title_lower for kw in title_keywords):
                    return hwnd
            return None

        hwnd = _find()
        is_fresh_launch = False

        if not hwnd:
            is_fresh_launch = True
            print(f"[WindowsAdapter] STT window not found. Launching browser: {url}...", flush=True)
            # Launch via browser or default handler
            try:
                cmd = [browser_cmd]
                if profile:
                    cmd.append(f"--profile-directory={profile}")
                cmd.append(url)
                subprocess.Popen(cmd, shell=True)
            except Exception:
                os.startfile(url)

            for _ in range(40):
                time.sleep(0.2)
                hwnd = _find()
                if hwnd:
                    break

        if not hwnd:
            return None, False

        self._user32.ShowWindow(hwnd, 9)
        self._user32.SetForegroundWindow(hwnd)
        time.sleep(0.06)
        return hwnd, is_fresh_launch

    def focus_stt_document_canvas(self, win_handle: Any) -> bool:
        if not self._user32 or not win_handle:
            return False
        import ctypes

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long)
            ]

        rect = RECT()
        if self._user32.GetWindowRect(win_handle, ctypes.byref(rect)):
            cx = rect.left + (rect.right - rect.left) // 2
            cy = rect.top + (rect.bottom - rect.top) // 2

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            orig_pt = POINT()
            self._user32.GetCursorPos(ctypes.byref(orig_pt))

            # Move and click
            self._user32.SetCursorPos(cx, cy)
            time.sleep(0.02)
            # MOUSEEVENTF_LEFTDOWN = 0x0002, MOUSEEVENTF_LEFTUP = 0x0004
            self._user32.mouse_event(0x0002, 0, 0, 0, 0)
            self._user32.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(0.05)
            self._user32.SetCursorPos(orig_pt.x, orig_pt.y)
            return True
        return False

    def wait_for_canvas_ready(self, win_handle: Any, timeout: float = 25.0, interval: float = 1.5) -> bool:
        """
        Empirically verifies that the Google Docs editor canvas is loaded, responsive,
        and accepting keystrokes by sending an interactive probe token, copying it,
        and validating its presence in the clipboard before proceeding.
        """
        from pynput.keyboard import Controller, Key
        import pyperclip

        probe_token = "STTRDY"
        start_time = time.time()
        kb = Controller()
        attempt = 0

        while time.time() - start_time < timeout:
            attempt += 1
            try:
                pyperclip.copy("")
            except Exception:
                pass

            if self._user32 and win_handle:
                self._user32.ShowWindow(win_handle, 9)
                self._user32.SetForegroundWindow(win_handle)
                time.sleep(0.04)

            self.focus_stt_document_canvas(win_handle)
            time.sleep(0.05)

            # Type probe token
            kb.type(probe_token)
            time.sleep(0.05)

            # Select all and copy
            with kb.pressed(Key.ctrl):
                kb.press('a')
                kb.release('a')
                time.sleep(0.03)
                kb.press('c')
                kb.release('c')
            time.sleep(0.08)

            clip = self.get_clipboard_text()
            if probe_token.lower() in clip.lower():
                # Cleanup probe token
                with kb.pressed(Key.ctrl):
                    kb.press('a')
                    kb.release('a')
                time.sleep(0.03)
                kb.press(Key.backspace)
                kb.release(Key.backspace)
                time.sleep(0.04)
                try:
                    pyperclip.copy("")
                except Exception:
                    pass
                print(f"[WindowsAdapter] Canvas ready confirmed in {time.time() - start_time:.2f}s (attempt {attempt}).", flush=True)
                return True

            time.sleep(interval)

        print(f"[WindowsAdapter] Canvas ready probe timed out after {timeout}s.", flush=True)
        return False

    def send_antigravity_ctrl_m(self) -> None:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        kb.release(Key.alt_r)
        kb.release(Key.alt_l)
        kb.release(Key.ctrl_l)
        kb.release(Key.ctrl_r)
        time.sleep(0.02)
        with kb.pressed(Key.ctrl):
            kb.press('m')
            time.sleep(0.03)
            kb.release('m')

    def prepare_antigravity_prompt_field(self) -> None:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.ctrl):
            kb.press('l')
            kb.release('l')
        time.sleep(0.04)
        with kb.pressed(Key.ctrl):
            kb.press(Key.end)
            kb.release(Key.end)
        time.sleep(0.03)
        with kb.pressed(Key.shift):
            kb.press(Key.enter)
            kb.release(Key.enter)
        time.sleep(0.03)
        kb.type("> ")
        time.sleep(0.04)

    def send_google_docs_start_voice(self) -> None:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.ctrl):
            with kb.pressed(Key.shift):
                kb.press('s')
                time.sleep(0.03)
                kb.release('s')

    def send_google_docs_stop_and_cut(self, win_handle: Any) -> str:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        # Stop voice typing
        with kb.pressed(Key.ctrl):
            with kb.pressed(Key.shift):
                kb.press('s')
                time.sleep(0.03)
                kb.release('s')
        time.sleep(0.08)

        if win_handle:
            self.focus_stt_document_canvas(win_handle)
            time.sleep(0.04)

        # Select all
        with kb.pressed(Key.ctrl):
            kb.press('a')
            kb.release('a')
        time.sleep(0.04)

        # Cut
        with kb.pressed(Key.ctrl):
            kb.press('x')
            kb.release('x')
        time.sleep(0.08)

        return self.get_clipboard_text()

    def paste_into_antigravity(self, text: str) -> None:
        if not self.ensure_antigravity_focused():
            return
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.ctrl):
            kb.press('l')
            kb.release('l')
        time.sleep(0.04)

        if text.strip():
            with kb.pressed(Key.ctrl):
                kb.press(Key.end)
                kb.release(Key.end)
            time.sleep(0.03)
            with kb.pressed(Key.shift):
                kb.press(Key.enter)
                kb.release(Key.enter)
            time.sleep(0.03)
            kb.type("> ")
            time.sleep(0.04)
            with kb.pressed(Key.ctrl):
                kb.press('v')
                kb.release('v')
            time.sleep(0.04)

    def get_master_volume(self) -> Optional[int]:
        try:
            # Simple PowerShell audio query
            cmd = "powershell -NoProfile -Command \"(New-Object -ComObject SAPI.SpVoice).Volume\""
            out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
            if out.isdigit():
                return int(out)
        except Exception:
            pass
        return None

    def set_master_volume(self, percent: int) -> None:
        try:
            # Set volume via PowerShell / nircmd if present or Windows media keys
            cmd = f"powershell -NoProfile -Command \"(New-Object -ComObject SAPI.SpVoice).Volume = {percent}\""
            subprocess.run(cmd, shell=True, check=False, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def get_clipboard_text(self) -> str:
        try:
            import pyperclip
            return pyperclip.paste().strip()
        except Exception:
            pass
        try:
            cmd = "powershell -NoProfile -Command Get-Clipboard"
            return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
        except Exception:
            return ""
