#!/usr/bin/env python3
"""
macOS Platform Adapter for Antigravity Voice Dictation.
Utilizes AppleScript (osascript), pbcopy/pbpaste, and native CoreAudio volume control.
"""

import subprocess
import time
from typing import Optional, List, Any, Tuple
from .base import PlatformAdapter

class MacOSAdapter(PlatformAdapter):
    """macOS implementation utilizing osascript (AppleScript) and pynput."""

    def __init__(self, antigravity_window_class: str = "Antigravity"):
        self.antigravity_app = antigravity_window_class

    def ensure_antigravity_focused(self) -> bool:
        try:
            cmd = f'osascript -e \'tell application "{self.antigravity_app}" to activate\''
            subprocess.run(cmd, shell=True, check=False, stderr=subprocess.DEVNULL)
            time.sleep(0.05)
            return True
        except Exception:
            return False

    def ensure_stt_window_focused(self, url: str, title_keywords: List[str], browser_cmd: str, profile: str) -> Tuple[Optional[Any], bool]:
        try:
            browser_name = "Google Chrome"
            if "thorium" in browser_cmd.lower():
                browser_name = "Thorium"
            elif "brave" in browser_cmd.lower():
                browser_name = "Brave Browser"

            # Check if browser was already running
            check_running = subprocess.check_output(
                ["osascript", "-e", f'application "{browser_name}" is running'],
                stderr=subprocess.DEVNULL
            ).decode().strip()
            is_fresh_launch = (check_running != "true")

            script = f'''
            tell application "{browser_name}"
                activate
                open location "{url}"
            end tell
            '''
            subprocess.run(["osascript", "-e", script], check=False, stderr=subprocess.DEVNULL)
            time.sleep(0.3)
            return browser_name, is_fresh_launch
        except Exception as e:
            print(f"[MacOSAdapter] Error launching browser: {e}", flush=True)
            return None, False

    def focus_stt_document_canvas(self, win_handle: Any) -> bool:
        try:
            from pynput.mouse import Controller, Button
            mouse = Controller()
            orig_pos = mouse.position
            # Center click screen approximation or current active window
            mouse.click(Button.left, 1)
            time.sleep(0.04)
            mouse.position = orig_pos
            return True
        except Exception:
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

            if win_handle:
                try:
                    subprocess.run(["osascript", "-e", f'tell application "{win_handle}" to activate'], check=False, stderr=subprocess.DEVNULL)
                    time.sleep(0.04)
                except Exception:
                    pass

            self.focus_stt_document_canvas(win_handle)
            time.sleep(0.05)

            # Type probe token
            kb.type(probe_token)
            time.sleep(0.05)

            # Select all and copy (Cmd+A, Cmd+C)
            with kb.pressed(Key.cmd):
                kb.press('a')
                kb.release('a')
                time.sleep(0.03)
                kb.press('c')
                kb.release('c')
            time.sleep(0.08)

            clip = self.get_clipboard_text()
            if probe_token.lower() in clip.lower():
                # Cleanup probe token: Cmd+A -> Backspace
                with kb.pressed(Key.cmd):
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
                print(f"[MacOSAdapter] Canvas ready confirmed in {time.time() - start_time:.2f}s (attempt {attempt}).", flush=True)
                return True

            time.sleep(interval)

        print(f"[MacOSAdapter] Canvas ready probe timed out after {timeout}s.", flush=True)
        return False

    def send_antigravity_ctrl_m(self) -> None:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.ctrl):
            kb.press('m')
            time.sleep(0.03)
            kb.release('m')

    def prepare_antigravity_prompt_field(self) -> None:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.cmd):
            kb.press('l')
            kb.release('l')
        time.sleep(0.04)
        with kb.pressed(Key.cmd):
            kb.press(Key.down)
            kb.release(Key.down)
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
        with kb.pressed(Key.cmd):
            with kb.pressed(Key.shift):
                kb.press('s')
                time.sleep(0.03)
                kb.release('s')

    def send_google_docs_stop_and_cut(self, win_handle: Any) -> str:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        # Stop recording (Cmd+Shift+S)
        with kb.pressed(Key.cmd):
            with kb.pressed(Key.shift):
                kb.press('s')
                time.sleep(0.03)
                kb.release('s')
        time.sleep(0.08)

        # Select all (Cmd+A)
        with kb.pressed(Key.cmd):
            kb.press('a')
            kb.release('a')
        time.sleep(0.04)

        # Cut (Cmd+X)
        with kb.pressed(Key.cmd):
            kb.press('x')
            kb.release('x')
        time.sleep(0.08)

        return self.get_clipboard_text()

    def paste_into_antigravity(self, text: str) -> None:
        if not self.ensure_antigravity_focused():
            return
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.cmd):
            kb.press('l')
            kb.release('l')
        time.sleep(0.04)

        if text.strip():
            with kb.pressed(Key.cmd):
                kb.press(Key.down)
                kb.release(Key.down)
            time.sleep(0.03)
            with kb.pressed(Key.shift):
                kb.press(Key.enter)
                kb.release(Key.enter)
            time.sleep(0.03)
            kb.type("> ")
            time.sleep(0.04)
            with kb.pressed(Key.cmd):
                kb.press('v')
                kb.release('v')
            time.sleep(0.04)

    def get_master_volume(self) -> Optional[int]:
        try:
            out = subprocess.check_output(
                ["osascript", "-e", "output volume of (get volume settings)"],
                stderr=subprocess.DEVNULL
            ).decode().strip()
            if out.isdigit():
                return int(out)
        except Exception:
            pass
        return None

    def set_master_volume(self, percent: int) -> None:
        try:
            subprocess.run(
                ["osascript", "-e", f"set volume output volume {percent}"],
                check=False,
                stderr=subprocess.DEVNULL
            )
        except Exception:
            pass

    def get_clipboard_text(self) -> str:
        try:
            return subprocess.check_output(["pbpaste"], stderr=subprocess.DEVNULL).decode().strip()
        except Exception:
            pass
        try:
            import pyperclip
            return pyperclip.paste().strip()
        except Exception:
            pass
        return ""
