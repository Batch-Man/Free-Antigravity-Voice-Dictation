#!/usr/bin/env python3
"""
Linux Platform Adapter for Antigravity Voice Dictation.
Clean X11 window management (Antigravity CLI terminal & Antigravity GUI),
hardware-level pynput/XTest key injection, AT-SPI multi-line prompt extraction, and audio control.
"""

import ctypes
import os
import subprocess
import threading
import time
import re
from typing import Optional, Tuple, List, Sequence
from .base import PlatformAdapter


class _XKeyState(ctypes.Structure):
    _fields_ = [
        ("c_class", ctypes.c_ubyte),
        ("length", ctypes.c_ubyte),
        ("num_keys", ctypes.c_short),
        ("keys", ctypes.c_ubyte * 32),
    ]


class _XDeviceState(ctypes.Structure):
    _fields_ = [
        ("device_id", ctypes.c_ulong),
        ("num_classes", ctypes.c_int),
        ("data", ctypes.c_void_p),
    ]


class _XDeviceInfo(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_ulong),
        ("type", ctypes.c_ulong),
        ("name", ctypes.c_char_p),
        ("num_classes", ctypes.c_int),
        ("use", ctypes.c_int),
        ("inputclassinfo", ctypes.c_void_p),
    ]


class _X11XTestInjector:
    """
    Zero-fork, atomic X11 XTest key injector with libXi XTEST slave verification.
    Replaces `xdotool key --clearmodifiers`, which re-presses modifiers onto the
    Virtual core XTEST keyboard slave device when users release keys mid-call,
    leaving Control_L / Shift_L / Alt_R permanently stuck DOWN in X11.
    """

    _MOD_NAMES = (
        "Control_L", "Control_R",
        "Shift_L", "Shift_R",
        "Alt_L", "Alt_R",
        "ISO_Level3_Shift", "Mode_switch",
    )

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._x11 = None
        self._xtst = None
        self._xi = None
        self._libs_loaded = False
        self._xtest_dev_id: Optional[int] = None

    def _ensure_libs(self) -> bool:
        if self._libs_loaded:
            return self._x11 is not None and self._xtst is not None
        self._libs_loaded = True
        try:
            x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
            xtst = ctypes.cdll.LoadLibrary("libXtst.so.6")

            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            x11.XCloseDisplay.restype = ctypes.c_int
            x11.XFlush.argtypes = [ctypes.c_void_p]
            x11.XFlush.restype = ctypes.c_int
            x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
            x11.XSync.restype = ctypes.c_int
            x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            x11.XQueryKeymap.restype = ctypes.c_int
            x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
            x11.XStringToKeysym.restype = ctypes.c_ulong
            x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            x11.XKeysymToKeycode.restype = ctypes.c_ubyte

            xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
            xtst.XTestFakeKeyEvent.restype = ctypes.c_int

            self._x11 = x11
            self._xtst = xtst
        except Exception as e:
            print(f"[X11Injector] Failed to load libX11/libXtst: {e}", flush=True)
            return False

        try:
            xi = ctypes.cdll.LoadLibrary("libXi.so.6")
            xi.XListInputDevices.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
            xi.XListInputDevices.restype = ctypes.POINTER(_XDeviceInfo)
            xi.XFreeDeviceList.argtypes = [ctypes.POINTER(_XDeviceInfo)]
            xi.XOpenDevice.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            xi.XOpenDevice.restype = ctypes.c_void_p
            xi.XCloseDevice.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            xi.XQueryDeviceState.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            xi.XQueryDeviceState.restype = ctypes.POINTER(_XDeviceState)
            xi.XFreeDeviceState.argtypes = [ctypes.POINTER(_XDeviceState)]
            self._xi = xi
        except Exception:
            self._xi = None
        return True

    def _keycode(self, d, name: str) -> int:
        ks = self._x11.XStringToKeysym(name.encode("ascii"))
        if not ks:
            return 0
        return int(self._x11.XKeysymToKeycode(d, ks))

    def _open_xtest_device(self, d):
        if self._xi is None:
            return None
        try:
            if self._xtest_dev_id is None:
                n = ctypes.c_int(0)
                devs = self._xi.XListInputDevices(d, ctypes.byref(n))
                if not devs:
                    return None
                try:
                    for i in range(n.value):
                        nm = devs[i].name.decode("utf-8", errors="ignore") if devs[i].name else ""
                        if "XTEST keyboard" in nm:
                            self._xtest_dev_id = int(devs[i].id)
                            break
                finally:
                    self._xi.XFreeDeviceList(devs)
            if self._xtest_dev_id is None:
                return None
            return self._xi.XOpenDevice(d, self._xtest_dev_id)
        except Exception:
            return None

    def _get_xtest_down_locked(self, d, dev) -> List[int]:
        if self._xi is None or not dev:
            return []
        st = self._xi.XQueryDeviceState(d, dev)
        if not st:
            return []
        down: List[int] = []
        try:
            ptr = st.contents.data
            if not ptr:
                return []
            for _ in range(st.contents.num_classes):
                ks = ctypes.cast(ptr, ctypes.POINTER(_XKeyState)).contents
                if ks.c_class == 0:  # KeyClass
                    max_k = min(256, max(0, int(ks.num_keys)))
                    for c in range(max_k):
                        if ks.keys[c // 8] & (1 << (c % 8)):
                            down.append(c)
                if ks.length <= 0:
                    break
                ptr += ks.length
        finally:
            self._xi.XFreeDeviceState(st)
        return down

    def _release_xtest_locked(self, d, dev) -> List[int]:
        """Releases any keys currently stuck down on the Virtual core XTEST keyboard ONLY."""
        stuck = self._get_xtest_down_locked(d, dev)
        if stuck:
            for kc in stuck:
                self._xtst.XTestFakeKeyEvent(d, kc, 0, 0)
            self._x11.XSync(d, 0)
        return stuck

    def _get_active_modifier_keycodes(self, d) -> List[int]:
        keys = (ctypes.c_ubyte * 32)()
        self._x11.XQueryKeymap(d, ctypes.byref(keys))
        active = []
        for nm in self._MOD_NAMES:
            kc = self._keycode(d, nm)
            if kc and (keys[kc // 8] & (1 << (kc % 8))):
                active.append(kc)
        return active

    def _wait_mods_up_locked(self, d, dev, timeout: float = 0.22) -> None:
        self._release_xtest_locked(d, dev)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self._get_active_modifier_keycodes(d):
                return
            time.sleep(0.01)

    def release_stuck_xtest_keys(self) -> List[int]:
        if not self._ensure_libs():
            return []
        with self._lock:
            d = self._x11.XOpenDisplay(None)
            if not d:
                return []
            dev = None
            try:
                dev = self._open_xtest_device(d)
                released = self._release_xtest_locked(d, dev)
                if released:
                    print(f"[X11Injector] Released stuck XTEST keycodes: {released}", flush=True)
                return released
            finally:
                if dev and self._xi is not None:
                    self._xi.XCloseDevice(d, dev)
                self._x11.XCloseDisplay(d)

    def wait_for_modifiers_up(self, timeout: float = 0.22) -> None:
        if not self._ensure_libs():
            return
        with self._lock:
            d = self._x11.XOpenDisplay(None)
            if not d:
                return
            dev = None
            try:
                dev = self._open_xtest_device(d)
                self._wait_mods_up_locked(d, dev, timeout=timeout)
            finally:
                if dev and self._xi is not None:
                    self._xi.XCloseDevice(d, dev)
                self._x11.XCloseDisplay(d)

    def send_sequence(
        self,
        steps: Sequence[Tuple[str, Sequence[str]]],
        wait_mods: bool = True,
        mod_settle_s: float = 0.010,
        hold_s: float = 0.010,
        step_gap_s: float = 0.012,
    ) -> bool:
        """
        Atomically executes a sequence of (keysym_name, modifier_names) chords via XTest.
        Every pressed modifier is guaranteed released in finally, and the XTEST slave
        device is verified empty before returning.
        """
        if not steps or not self._ensure_libs():
            return False
        with self._lock:
            d = self._x11.XOpenDisplay(None)
            if not d:
                return False
            dev = None
            try:
                dev = self._open_xtest_device(d)
                if wait_mods:
                    self._wait_mods_up_locked(d, dev, timeout=0.22)
                else:
                    self._release_xtest_locked(d, dev)

                for idx, (key_name, mod_names) in enumerate(steps):
                    key_kc = self._keycode(d, key_name)
                    if not key_kc:
                        print(f"[X11Injector] Unknown keysym {key_name!r}, skipping.", flush=True)
                        continue
                    mod_kcs = [kc for m in mod_names if (kc := self._keycode(d, m))]
                    pressed_mods: List[int] = []
                    key_pressed = False
                    try:
                        for mk in mod_kcs:
                            self._xtst.XTestFakeKeyEvent(d, mk, 1, 0)
                            pressed_mods.append(mk)
                        if pressed_mods:
                            self._x11.XSync(d, 0)
                            time.sleep(mod_settle_s)
                        self._xtst.XTestFakeKeyEvent(d, key_kc, 1, 0)
                        key_pressed = True
                        self._x11.XSync(d, 0)
                        time.sleep(hold_s)
                    finally:
                        if key_pressed:
                            self._xtst.XTestFakeKeyEvent(d, key_kc, 0, 0)
                            self._x11.XSync(d, 0)
                        for mk in reversed(pressed_mods):
                            self._xtst.XTestFakeKeyEvent(d, mk, 0, 0)
                        if pressed_mods:
                            self._x11.XSync(d, 0)
                    if idx + 1 < len(steps):
                        time.sleep(step_gap_s)

                # Post-flight guarantee: let Xorg InputThread settle briefly, then ensure XTEST slave is empty.
                time.sleep(0.008)
                released = self._release_xtest_locked(d, dev)
                if released:
                    print(f"[X11Injector] Post-flight released stuck XTEST keycodes: {released}", flush=True)
                return True
            except Exception as e:
                print(f"[X11Injector] Error in send_sequence: {e}", flush=True)
                try:
                    self._release_xtest_locked(d, dev)
                except Exception:
                    pass
                return False
            finally:
                if dev and self._xi is not None:
                    self._xi.XCloseDevice(d, dev)
                self._x11.XCloseDisplay(d)


class LinuxAdapter(PlatformAdapter):
    """Linux implementation utilizing X11 window management, AT-SPI, and pactl volume control."""

    def __init__(self, antigravity_window_class: Optional[str] = "antigravity.antigravity"):
        super().__init__()
        self.antigravity_class = antigravity_window_class or "antigravity.antigravity"
        self.antigravity_window_class = self.antigravity_class
        self._cached_term_obj = None
        self._atspi_lock = threading.Lock()
        self._cached_cli_info: Optional[Tuple[str, str, str]] = None
        self._cache_timestamp: float = 0.0
        self._injector = _X11XTestInjector()
        try:
            from config import USE_EMBEDDED_CLI
            self._use_embedded = bool(USE_EMBEDDED_CLI)
        except Exception:
            self._use_embedded = False
        self._embedded_cli = None
        self._embedded_lock = threading.Lock()
        self._embedded_alive_cache = False
        self._embedded_alive_ts = 0.0
        if self._use_embedded:
            try:
                from embedded_cli import EmbeddedCliClient
                self._embedded_cli = EmbeddedCliClient()
            except Exception as e:
                print(f"[LinuxAdapter] Embedded CLI unavailable, falling back to window mode: {e}", flush=True)
                self._use_embedded = False

    def _set_embedded_alive(self, alive: bool) -> None:
        with self._embedded_lock:
            self._embedded_alive_cache = bool(alive)
            self._embedded_alive_ts = time.monotonic() if alive else 0.0

    def is_embedded_cli_active(self) -> bool:
        """Thread-safe TTL-cached check whether the headless embedded VTE host is active."""
        if not (self._use_embedded and self._embedded_cli):
            return False
        now = time.monotonic()
        with self._embedded_lock:
            if (now - self._embedded_alive_ts) < 0.5:
                return self._embedded_alive_cache
        alive = self._embedded_cli.is_alive()
        self._set_embedded_alive(alive)
        return alive

    def prewarm(self) -> None:
        """Pre-starts the embedded VTE agy host (or warms AT-SPI cache in legacy mode)."""
        if self._use_embedded and self._embedded_cli:
            ok = self._embedded_cli.ensure_running(wait_ready_s=8.0)
            self._set_embedded_alive(ok)
            print(f"[LinuxAdapter] Embedded CLI prewarm ready={ok}", flush=True)
        else:
            self.find_cli_window()
            self.get_terminal_snapshot()

    def _get_active_window_id(self) -> Optional[int]:
        """Resolves the real active application window, filtering out utility overlays and docks."""
        # 1. Primary: query _NET_ACTIVE_WINDOW directly from the X11 root window
        try:
            out = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], stderr=subprocess.DEVNULL).decode()
            for part in out.split():
                if part.startswith("0x"):
                    val = int(part, 16)
                    if val > 0:
                        try:
                            wtype = subprocess.check_output(["xprop", "-id", hex(val), "_NET_WM_WINDOW_TYPE"], stderr=subprocess.DEVNULL).decode()
                            if any(t in wtype for t in ["_NET_WM_WINDOW_TYPE_DOCK", "_NET_WM_WINDOW_TYPE_DESKTOP", "_NET_WM_WINDOW_TYPE_UTILITY"]):
                                break
                            return val
                        except Exception:
                            return val
        except Exception:
            pass

        # 2. Secondary fallback: xdotool getactivewindow
        try:
            out = subprocess.check_output(["xdotool", "getactivewindow"], stderr=subprocess.DEVNULL).decode().strip()
            if out.isdigit():
                val = int(out)
                try:
                    wtype = subprocess.check_output(["xprop", "-id", hex(val), "_NET_WM_WINDOW_TYPE"], stderr=subprocess.DEVNULL).decode()
                    if not any(t in wtype for t in ["_NET_WM_WINDOW_TYPE_DOCK", "_NET_WM_WINDOW_TYPE_DESKTOP", "_NET_WM_WINDOW_TYPE_UTILITY"]):
                        return val
                except Exception:
                    return val
        except Exception:
            pass
        return None

    def get_active_window_id(self) -> Optional[int]:
        return self._get_active_window_id()

    def focus_window_id(self, win_id: int) -> bool:
        """Brings the specified window to front, switching workspaces if necessary, and focuses it."""
        try:
            active_id = self._get_active_window_id()
            if active_id and active_id == win_id:
                return True

            hex_id = hex(win_id)
            # Query workspace/desktop index directly for this window (faster than listing all windows via wmctrl -l)
            try:
                out = subprocess.check_output(["xprop", "-id", hex_id, "_NET_WM_DESKTOP"], stderr=subprocess.DEVNULL).decode()
                parts = out.split("=")
                if len(parts) >= 2:
                    desk_idx = parts[1].strip()
                    if desk_idx.isdigit() and desk_idx != "-1":
                        subprocess.run(["wmctrl", "-s", desk_idx], check=False)
                        time.sleep(0.015)
            except Exception:
                pass

            subprocess.run(["wmctrl", "-i", "-a", hex_id], check=False, timeout=2.0)
            subprocess.run(["xdotool", "windowactivate", "--sync", hex_id], check=False, timeout=2.0)
            time.sleep(0.02)
            final_id = self._get_active_window_id()
            return bool(final_id and final_id == win_id)
        except Exception as e:
            print(f"[LinuxAdapter] Error focusing window {win_id}: {e}", flush=True)
            return False

    def find_cli_window(self) -> Optional[Tuple[str, str, str]]:
        """
        Locates the Antigravity CLI terminal window via wmctrl with smart X11 handle caching.
        Eliminates repeated shell wmctrl forks per second when window is already known.
        Matches window title containing 'antigravity cli' or 'anti-gravity cli'.
        Returns: (win_id, desktop_idx, title) or None.
        """
        if self.is_embedded_cli_active():
            return ("embedded", "-1", "Antigravity CLI (Embedded)")
        return self._find_external_cli_window()

    def _find_external_cli_window(self) -> Optional[Tuple[str, str, str]]:
        now = time.time()
        if self._cached_cli_info:
            if (now - self._cache_timestamp) < 1.0:
                return self._cached_cli_info
            cached_id, cached_desk, cached_title = self._cached_cli_info
            try:
                # Fast single-window verification (<25ms vs full process table list)
                ret = subprocess.run(["xdotool", "getwindowname", cached_id], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                if ret.returncode == 0 and re.search(r"anti[\s_-]?gravity[\s_-]?cli", ret.stdout, re.IGNORECASE):
                    self._cache_timestamp = now
                    return self._cached_cli_info
            except Exception:
                pass
            self._cached_cli_info = None

        try:
            out = subprocess.check_output(["wmctrl", "-l"], stderr=subprocess.DEVNULL).decode()
            for line in out.strip().split("\n"):
                parts = line.split(None, 3)
                if len(parts) >= 4:
                    win_id, desktop_idx, host, title = parts[0], parts[1], parts[2], parts[3]
                    if re.search(r"anti[\s_-]?gravity[\s_-]?cli", title, re.IGNORECASE):
                        # Ensure CLI terminal is strictly unpinned/non-sticky and stays in its own workspace
                        subprocess.run(["wmctrl", "-i", "-r", win_id, "-b", "remove,sticky,above"], check=False)
                        self._cached_cli_info = (win_id, desktop_idx, title)
                        self._cache_timestamp = now
                        return win_id, desktop_idx, title
        except Exception as e:
            print(f"[LinuxAdapter] Error searching windows: {e}", flush=True)
        return None

    def ensure_cli_focused(self) -> bool:
        """Ensures Antigravity CLI is reachable (embedded PTY needs ZERO workspace/focus switch)."""
        if self._use_embedded and self._embedded_cli:
            if self._embedded_cli.ensure_running(wait_ready_s=6.0):
                self._set_embedded_alive(True)
                return True
            self._set_embedded_alive(False)
            print("[LinuxAdapter] Embedded CLI failed to start; falling back to external CLI window.", flush=True)
        try:
            win_info = self._find_external_cli_window()
            if not win_info:
                print("[LinuxAdapter] Antigravity CLI terminal window not found.", flush=True)
                return False

            win_id, desktop_idx, title = win_info
            if win_id == "embedded":
                return False

            active_id = self._get_active_window_id()
            if active_id and active_id == int(win_id, 16):
                return True

            if desktop_idx and desktop_idx != "-1":
                subprocess.run(["wmctrl", "-s", str(desktop_idx)], check=False)
                time.sleep(0.02)

            subprocess.run(["wmctrl", "-i", "-a", win_id], check=False)
            subprocess.run(["xdotool", "windowactivate", "--sync", win_id], check=False)
            time.sleep(0.03)
            return True
        except Exception as e:
            print(f"[LinuxAdapter] Error focusing Antigravity CLI: {e}", flush=True)
            return False

    def is_recording_active(self) -> bool:
        """Zero-fork /proc/*/comm check for active arecord / pw-record capture (<0.2ms)."""
        try:
            for entry in os.listdir("/proc"):
                if not entry.isdigit():
                    continue
                try:
                    with open(f"/proc/{entry}/comm", "r", encoding="utf-8", errors="ignore") as f:
                        if f.read().strip() in ("arecord", "pw-record"):
                            return True
                except OSError:
                    continue
            return False
        except Exception:
            return False

    def release_stuck_xtest_modifiers(self) -> None:
        """Releases any keys stuck on the Virtual core XTEST keyboard (never affects physical fingers)."""
        self._injector.release_stuck_xtest_keys()

    def _verify_external_cli_focused(self) -> bool:
        """Fail-closed check: guarantees external Antigravity CLI window has active X11 focus."""
        win_info = self._find_external_cli_window()
        if not win_info or win_info[0] == "embedded":
            return False
        cli_id = int(win_info[0], 16)
        active_id = self._get_active_window_id()
        if active_id != cli_id:
            if not self._focus_external_cli_window(win_info):
                return False
            active_id = self._get_active_window_id()
        return active_id == cli_id

    def _focus_external_cli_window(self, win_info: Tuple[str, str, str]) -> bool:
        win_id, desktop_idx, _title = win_info
        if win_id == "embedded":
            return False
        if desktop_idx and desktop_idx != "-1":
            subprocess.run(["wmctrl", "-s", str(desktop_idx)], check=False)
            time.sleep(0.02)
        subprocess.run(["wmctrl", "-i", "-a", win_id], check=False)
        subprocess.run(["xdotool", "windowactivate", "--sync", win_id], check=False)
        time.sleep(0.03)
        return True

    def send_f5(self) -> None:
        """Sends F5 straight to embedded VTE PTY (zero focus switch), or fail-closed atomic XTest."""
        if self.is_embedded_cli_active():
            if self._embedded_cli.send_keys("f5"):
                return
            self._set_embedded_alive(False)
        if not self._verify_external_cli_focused():
            print("[LinuxAdapter] Refusing send_f5: CLI not active/focused.", flush=True)
            return
        self._injector.send_sequence([("F5", ())], wait_mods=True)

    def send_escape(self) -> None:
        """Sends Escape straight to embedded VTE PTY (zero focus switch), or fail-closed atomic XTest."""
        if self.is_embedded_cli_active():
            if self._embedded_cli.send_keys("escape"):
                return
            self._set_embedded_alive(False)
        if not self._verify_external_cli_focused():
            print("[LinuxAdapter] Refusing send_escape: CLI not active/focused.", flush=True)
            return
        self._injector.send_sequence([("Escape", ())], wait_mods=True)

    def _get_terminal_atspi_lines(self) -> Optional[list]:
        """Fetch terminal text via AT-SPI using getText(0, -1) (VTE-safe; never overshoots offset).
        Re-discovers the terminal widget if the cached object raises or returns empty text."""
        def _read_text(obj) -> Optional[str]:
            ti = obj.queryText()
            return ti.getText(0, -1)

        with self._atspi_lock:
            if self._cached_term_obj:
                try:
                    full = _read_text(self._cached_term_obj)
                    if full and full.strip():
                        return full.split('\n')
                    self._cached_term_obj = None
                except Exception:
                    self._cached_term_obj = None

            try:
                import pyatspi
                desktop = pyatspi.Registry.getDesktop(0)

                def find_term(obj):
                    try:
                        if obj.getRoleName() == 'terminal':
                            return obj
                    except Exception:
                        pass
                    for c in obj:
                        res = find_term(c)
                        if res:
                            return res
                    return None

                for app in desktop:
                    if 'terminal' in app.name.lower():
                        for win in app:
                            if 'antigravity cli' in win.name.lower():
                                t = find_term(win)
                                if t:
                                    full = _read_text(t)
                                    if full and full.strip():
                                        self._cached_term_obj = t
                                        return full.split('\n')
            except Exception as e:
                print(f"[LinuxAdapter] Error reading terminal lines via AT-SPI: {e}", flush=True)
            return None

    @staticmethod
    def _find_divider_indices(lines: List[str]) -> List[int]:
        indices = []
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if len(stripped) > 10 and (stripped.count('\u2500') > len(stripped) * 0.7 or stripped.count('-') > len(stripped) * 0.7):
                indices.append(idx)
        return indices

    @staticmethod
    def _parse_prompt_from_lines(lines: List[str], divider_indices: List[int]) -> str:
        # 1. Search divider pairs from bottom to top for the block containing the prompt ('>')
        if len(divider_indices) >= 2:
            for k in range(len(divider_indices) - 2, -1, -1):
                block = lines[divider_indices[k] + 1 : divider_indices[k + 1]]
                if any(pl.strip().startswith('>') for pl in block):
                    cleaned = []
                    for pl in block:
                        s = pl.strip()
                        if s.startswith('●') or (s.startswith('cron (') and not s.startswith('>')):
                            continue
                        if s.startswith('>'):
                            s = s[1:].strip()
                        if s:
                            cleaned.append(s)
                    return ' '.join(cleaned)

        # 2. Check below the last divider (if prompt is below all dividers)
        if divider_indices:
            trailing_block = lines[divider_indices[-1] + 1 :]
            for idx_tb, pl in enumerate(trailing_block):
                s = pl.strip()
                if s.startswith('>') and not s.startswith('> Ran') and not s.startswith('> Thought'):
                    cleaned = [s[1:].strip()]
                    for j in range(idx_tb + 1, len(trailing_block)):
                        next_s = trailing_block[j].strip()
                        if 'esc to' in next_s or 'enter or f5' in next_s or next_s.startswith('●') or '\u2500' in next_s:
                            break
                        if next_s:
                            cleaned.append(next_s)
                    res = ' '.join(c for c in cleaned if c).strip()
                    if res:
                        return res

        # 3. Fallback: backwards search from bottom for the active line starting with '>'
        for i in range(len(lines) - 1, -1, -1):
            s = lines[i].strip()
            if s.startswith('>') and not s.startswith('> Ran') and not s.startswith('> Thought'):
                collected = [s[1:].strip()]
                for j in range(i + 1, min(i + 30, len(lines))):
                    next_s = lines[j].strip()
                    if 'esc to' in next_s or 'enter or f5' in next_s or '\u2500' in next_s or '-' * 10 in next_s or next_s.startswith('●'):
                        break
                    if next_s:
                        collected.append(next_s)
                return ' '.join(c for c in collected if c).strip()
        return ""

    @staticmethod
    def _parse_status_from_lines(lines: List[str], divider_indices: List[int]) -> str:
        prompt_bot_div = -1
        if len(divider_indices) >= 2:
            for k in range(len(divider_indices) - 2, -1, -1):
                block = lines[divider_indices[k] + 1 : divider_indices[k + 1]]
                if any(pl.strip().startswith('>') for pl in block):
                    prompt_bot_div = divider_indices[k + 1]
                    break

        if prompt_bot_div != -1:
            status_lines = [s.strip() for s in lines[prompt_bot_div + 1 :] if s.strip()]
        elif divider_indices:
            status_lines = [s.strip() for s in lines[divider_indices[-1] + 1 :] if s.strip()]
        else:
            status_lines = [s.strip() for s in lines[-5:] if s.strip()]

        return ' '.join(sl for sl in status_lines if not (sl.count('\u2500') > len(sl) * 0.7 or sl.count('-') > len(sl) * 0.7))

    def get_terminal_snapshot(self) -> dict:
        """Single-pass AT-SPI snapshot returning prompt, status, and phase flags."""
        snap = {
            "readable": False,
            "prompt_text": "",
            "status_text": "",
            "is_recording": False,
            "is_starting": False,
            "is_transcribing": False,
            "is_no_speech": False,
        }
        if self.is_embedded_cli_active():
            lines = self._embedded_cli.get_lines()
            if lines is None:
                self._set_embedded_alive(False)
                return snap
        else:
            lines = self._get_terminal_atspi_lines()
        if not lines:
            return snap

        snap["readable"] = True
        try:
            divider_indices = self._find_divider_indices(lines)
            prompt_text = self._parse_prompt_from_lines(lines, divider_indices)
            status_text = self._parse_status_from_lines(lines, divider_indices)
            status_lower = status_text.lower()

            snap["prompt_text"] = prompt_text
            snap["status_text"] = status_text

            if status_lower:
                is_finishing = ("finish" in status_lower or "finaliz" in status_lower)
                is_transcribing_only = ("transcrib" in status_lower and "record" not in status_lower)
                has_recording = ("record" in status_lower or "listen" in status_lower)
                has_voice_hotkeys = ("esc to" in status_lower or "enter or f5" in status_lower or "f5 to insert" in status_lower)
                snap["is_recording"] = (not is_finishing and not is_transcribing_only and has_recording and has_voice_hotkeys)
                snap["is_starting"] = any(k in status_lower for k in ("connecting", "starting", "initializ")) and not snap["is_recording"]
                if "recording" not in status_lower:
                    snap["is_transcribing"] = any(k in status_lower for k in ("finish", "transcrib", "generat", "processing audio", "recogniz"))

            if len(divider_indices) >= 2:
                active_lines = lines[divider_indices[-2]:]
            elif divider_indices:
                active_lines = lines[divider_indices[-1]:]
            else:
                active_lines = lines[-6:]
            active_text = ' '.join(active_lines).lower()
            snap["is_no_speech"] = ("no speech detected" in active_text or "no speech" in active_text)
        except Exception as e:
            print(f"[LinuxAdapter] Error building terminal snapshot: {e}", flush=True)
        return snap

    def get_terminal_prompt_text(self) -> str:
        """Reads the complete prompt text from Antigravity CLI terminal using AT-SPI accessibility."""
        return self.get_terminal_snapshot()["prompt_text"]

    def get_terminal_status_text(self) -> str:
        """Reads all status text below the active prompt divider in Antigravity CLI terminal."""
        return self.get_terminal_snapshot()["status_text"]

    def is_terminal_recording(self) -> bool:
        """Returns True iff CLI status bar shows an active recording line."""
        return self.get_terminal_snapshot()["is_recording"]

    def is_terminal_recording_or_starting(self) -> bool:
        """Fast check during initiation: detects if CLI has started or is starting/connecting voice recording."""
        snap = self.get_terminal_snapshot()
        return snap["is_recording"] or snap["is_starting"]

    def is_terminal_transcribing(self) -> bool:
        """Checks if terminal status indicates active transcription, finalizing, or generation."""
        return self.get_terminal_snapshot()["is_transcribing"]

    def is_terminal_no_speech_detected(self) -> bool:
        """Checks if the current active turn displays 'No speech detected'."""
        return self.get_terminal_snapshot()["is_no_speech"]

    def clear_terminal_prompt(self, already_focused: bool = False) -> None:
        """Clears CLI prompt straight in embedded VTE PTY, or fail-closed atomic XTest in window mode."""
        if self.is_embedded_cli_active():
            if self._embedded_cli.send_keys("clear"):
                return
            self._set_embedded_alive(False)
        try:
            if not self._verify_external_cli_focused():
                print("[LinuxAdapter] Refusing clear_terminal_prompt: external CLI not active/focused.", flush=True)
                return

            self._injector.send_sequence(
                [
                    ("a", ("Control_L",)),
                    ("BackSpace", ()),
                    ("k", ("Control_L",)),
                    ("u", ("Control_L",)),
                    ("BackSpace", ()),
                ],
                wait_mods=True,
                mod_settle_s=0.010,
                hold_s=0.010,
                step_gap_s=0.010,
            )
        except Exception as e:
            print(f"[LinuxAdapter] Error in clear_terminal_prompt: {e}", flush=True)
            self.release_stuck_xtest_modifiers()

    def get_clipboard_text(self) -> str:
        """Reads current X11 clipboard content."""
        try:
            p = subprocess.run(["xclip", "-selection", "clipboard", "-o"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1.0)
            return p.stdout.decode("utf-8", errors="ignore")
        except Exception:
            try:
                import pyperclip
                return pyperclip.paste() or ""
            except Exception:
                return ""

    def copy_to_clipboard(self, text: str) -> None:
        """Copies text into X11 clipboard."""
        try:
            p = subprocess.Popen(["xclip", "-selection", "clipboard", "-i"], stdin=subprocess.PIPE)
            p.communicate(input=text.encode("utf-8"))
        except Exception:
            try:
                import pyperclip
                pyperclip.copy(text)
            except Exception:
                pass

    def snapshot_clipboard(self):
        """Captures current X11 clipboard including non-text MIME items (images, files)."""
        max_bytes = 25 * 1024 * 1024
        binary_targets = (
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/gif",
            "image/bmp",
            "text/uri-list",
            "x-special/gnome-copied-files",
            "application/octet-stream",
        )
        try:
            t_proc = subprocess.run(
                ["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=0.6,
            )
            if t_proc.returncode == 0 and t_proc.stdout:
                available = {line.strip() for line in t_proc.stdout.decode("utf-8", errors="ignore").splitlines()}
                for mime in binary_targets:
                    if mime in available:
                        d_proc = subprocess.run(
                            ["xclip", "-selection", "clipboard", "-o", "-t", mime],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL,
                            timeout=1.5,
                        )
                        if d_proc.returncode == 0 and d_proc.stdout and len(d_proc.stdout) <= max_bytes:
                            return ("binary", mime, d_proc.stdout)
        except Exception:
            pass
        return ("text", self.get_clipboard_text())

    def restore_clipboard(self, snapshot) -> None:
        """Restores a text or binary X11 clipboard snapshot."""
        if not snapshot:
            return
        if snapshot[0] == "binary":
            _, mime, data = snapshot
            try:
                p = subprocess.Popen(["xclip", "-selection", "clipboard", "-i", "-t", mime], stdin=subprocess.PIPE)
                p.communicate(input=data, timeout=2.0)
                return
            except Exception:
                return
        if snapshot[0] == "text":
            self.copy_to_clipboard(snapshot[1])

    def paste_clipboard(self) -> None:
        """Sends clean Ctrl+V via atomic XTest (zero stuck Control_L/Shift_L)."""
        self._injector.send_sequence([("v", ("Control_L",))], wait_mods=True)

    def paste_bullet_transcription(self, origin_window: Optional[int] = None, already_focused: bool = False) -> None:
        """
        Sends Shift+Enter, '> ', and Ctrl+V via atomic paired XTest chords.
        Never uses `xdotool --clearmodifiers`, so modifiers cannot stick on XTEST.
        """
        if origin_window and not already_focused:
            if not self.focus_window_id(origin_window):
                print(f"[LinuxAdapter] Refusing paste_bullet_transcription: could not verify focus on {hex(origin_window)}.", flush=True)
                return

        self._injector.send_sequence(
            [
                ("Return", ("Shift_L",)),
                ("period", ("Shift_L",)),
                ("space", ()),
                ("v", ("Control_L",)),
            ],
            wait_mods=True,
            mod_settle_s=0.010,
            hold_s=0.010,
            step_gap_s=0.012,
        )

    def type_text(self, text: str, win_id: Optional[int] = None) -> bool:
        """Types UTF-8 text directly into the focused or specified window without --clearmodifiers."""
        if not text:
            return True
        try:
            if win_id and self.get_active_window_id() != win_id:
                self.focus_window_id(win_id)
                time.sleep(0.02)
            self._injector.wait_for_modifiers_up(timeout=0.15)
            subprocess.run(["xdotool", "type", "--delay", "0", "--", text], check=False, timeout=2.0)
            return True
        except Exception as e:
            print(f"[LinuxAdapter] Error in type_text: {e}", flush=True)
            return False
        finally:
            self.release_stuck_xtest_modifiers()

    def backspace(self, count: int, win_id: Optional[int] = None) -> bool:
        """Sends backspace keypresses via atomic XTest (zero xdotool --clearmodifiers)."""
        if count <= 0:
            return True
        try:
            if win_id and self.get_active_window_id() != win_id:
                self.focus_window_id(win_id)
                time.sleep(0.02)
            return self._injector.send_sequence(
                [("BackSpace", ())] * int(count),
                wait_mods=True,
                hold_s=0.006,
                step_gap_s=0.006,
            )
        except Exception as e:
            print(f"[LinuxAdapter] Error in backspace: {e}", flush=True)
            return False

    def ensure_antigravity_focused(self) -> bool:
        """Finds Antigravity GUI window via wmctrl, switches workspace if needed, and activates it."""
        try:
            out = subprocess.check_output(["wmctrl", "-x", "-l"], stderr=subprocess.DEVNULL).decode()
            win_id, desktop_idx = None, None
            for line in out.strip().split("\n"):
                parts = line.split()
                if len(parts) >= 3:
                    wm_class = parts[2].lower()
                    if "antigravity" in wm_class or self.antigravity_class.lower() in wm_class:
                        win_id, desktop_idx = parts[0], parts[1]
                        break

            if not win_id:
                for line in out.strip().split("\n"):
                    if "antigravity" in line.lower():
                        parts = line.split()
                        if len(parts) >= 2:
                            win_id, desktop_idx = parts[0], parts[1]
                            break

            if not win_id:
                print("[LinuxAdapter] Antigravity window not found.", flush=True)
                return False

            try:
                active_id = self._get_active_window_id()
                if active_id and active_id == int(win_id, 16):
                    return True
            except Exception:
                pass

            if desktop_idx and desktop_idx != "-1":
                subprocess.run(["wmctrl", "-s", str(desktop_idx)], check=False)

            subprocess.run(["wmctrl", "-i", "-a", win_id], check=False)
            subprocess.run(["xdotool", "windowactivate", "--sync", win_id], check=False)
            time.sleep(0.05)
            return True
        except Exception as e:
            print(f"[LinuxAdapter] Error focusing Antigravity GUI: {e}", flush=True)
            return False

    def prepare_antigravity_prompt_field(self) -> None:
        """Focuses prompt text box, moves cursor to end (ctrl+End), and types bullet '> ' via atomic XTest."""
        self._injector.send_sequence(
            [
                ("End", ("Control_L",)),
                ("period", ("Shift_L",)),
                ("space", ()),
            ],
            wait_mods=True,
        )

    def send_antigravity_ctrl_m(self) -> None:
        """Sends native Ctrl+M via atomic XTest to toggle voice recording in Antigravity GUI."""
        self._injector.send_sequence([("m", ("Control_L",))], wait_mods=True)

    def get_master_volume(self) -> Optional[int]:
        """Gets current master volume percentage from pactl."""
        try:
            out = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], stderr=subprocess.DEVNULL).decode()
            matches = re.findall(r"(\d+)%", out)
            if matches:
                return int(matches[0])
        except Exception:
            pass
        return None

    def set_master_volume(self, percent: int) -> None:
        """Sets master volume percentage via pactl."""
        try:
            subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"], check=False)
        except Exception:
            pass

    def get_active_microphone_name(self) -> str:
        """
        Dynamically detects the human-friendly name of the active default input microphone.
        Queries pactl get-default-source + pactl list sources with 2.5s caching and arecord -l fallback.
        """
        now = time.time()
        if hasattr(self, "_cached_mic_name") and (now - getattr(self, "_cached_mic_time", 0.0) < 2.5):
            return self._cached_mic_name

        mic_name = ""
        try:
            def_source = subprocess.check_output(["pactl", "get-default-source"], stderr=subprocess.DEVNULL).decode().strip()
            out = subprocess.check_output(["pactl", "list", "sources"], stderr=subprocess.DEVNULL).decode()
            curr_name = ""
            curr_desc = ""
            for line in out.splitlines():
                line_str = line.strip()
                if line_str.startswith("Name:"):
                    curr_name = line_str.split(":", 1)[1].strip()
                elif (line_str.startswith("Description:") or line_str.startswith("device.description =")) and curr_name == def_source:
                    if line_str.startswith("Description:"):
                        curr_desc = line_str.split(":", 1)[1].strip()
                    else:
                        curr_desc = line_str.split("=", 1)[1].strip().strip("\"")
                    break

            if curr_desc:
                # Clean redundant suffixes like "Analog Stereo", "Mono", etc.
                cleaned = re.sub(r"\s+(Analog\s+Stereo|Digital\s+Stereo|Mono|Stereo|PulseAudio).*", "", curr_desc, flags=re.IGNORECASE).strip()
                mic_name = cleaned if cleaned else curr_desc
        except Exception:
            pass

        if not mic_name:
            try:
                out = subprocess.check_output(["arecord", "-l"], stderr=subprocess.DEVNULL).decode()
                for line in out.splitlines():
                    if "card" in line.lower() and "device" in line.lower():
                        match = re.search(r":\s*\[(.*?)\]", line)
                        if match:
                            mic_name = match.group(1).strip()
                            break
            except Exception:
                pass

        if not mic_name:
            mic_name = "Default Microphone"

        self._cached_mic_name = mic_name
        self._cached_mic_time = now
        return mic_name

    def get_playing_music_players(self) -> List[str]:
        """
        Dynamically detects actively playing music sources on the desktop via MPRIS2 & D-Bus.
        Differentiates between dedicated music players (e.g. HUD_Music_Player, Spotify, Rhythmbox)
        and video playback (e.g. VLC, MPV, YouTube videos, Netflix), returning only active music players.
        """
        active_music = []
        try:
            import dbus
            bus = dbus.SessionBus()
            dbus_obj = bus.get_object('org.freedesktop.DBus', '/org/freedesktop/DBus')
            dbus_iface = dbus.Interface(dbus_obj, 'org.freedesktop.DBus')

            KNOWN_VIDEO_PATTERNS = {'vlc', 'mpv', 'totem', 'celluloid', 'kodi', 'smplayer', 'parole', 'dragon', 'xine', 'netflix', 'plex', 'jellyfin', 'stremio'}
            KNOWN_MUSIC_PATTERNS = {'music', 'spotify', 'rhythmbox', 'amberol', 'clementine', 'strawberry', 'audacious', 'cmus', 'gmusicbrowser', 'lollypop', 'deadbeef', 'elisa', 'mpd', 'sayonara', 'quodlibet', 'cantata', 'pragha', 'tidal', 'deezer', 'bandcamp', 'ytmdesktop', 'apple-music', 'audible'}

            for name in bus.list_names():
                name_str = str(name)
                if not name_str.startswith('org.mpris.MediaPlayer2'):
                    continue

                try:
                    obj = bus.get_object(name_str, '/org/mpris/MediaPlayer2')
                    props = dbus.Interface(obj, 'org.freedesktop.DBus.Properties')
                    status = str(props.Get('org.mpris.MediaPlayer2.Player', 'PlaybackStatus'))
                    if status.lower() != 'playing':
                        continue

                    name_lower = name_str.lower()
                    # Skip known video players by bus name
                    if any(vp in name_lower for vp in KNOWN_VIDEO_PATTERNS):
                        continue

                    identity = ''
                    try:
                        identity = str(props.Get('org.mpris.MediaPlayer2', 'Identity')).lower()
                    except Exception:
                        pass

                    if any(vp in identity for vp in KNOWN_VIDEO_PATTERNS):
                        continue

                    # Direct music match by bus or identity
                    if any(mp in name_lower or mp in identity for mp in KNOWN_MUSIC_PATTERNS):
                        active_music.append(name_str)
                        continue

                    # Check process command line & binary
                    proc_is_music = False
                    proc_is_video = False
                    try:
                        pid = dbus_iface.GetConnectionUnixProcessID(name_str)
                        with open(f'/proc/{pid}/cmdline', 'r', errors='ignore') as f:
                            cmd = f.read().replace('\0', ' ').lower()
                        with open(f'/proc/{pid}/comm', 'r', errors='ignore') as f:
                            comm = f.read().strip().lower()

                        if any(vp in comm or vp in cmd for vp in KNOWN_VIDEO_PATTERNS):
                            proc_is_video = True
                        elif any(mp in comm or mp in cmd for mp in KNOWN_MUSIC_PATTERNS):
                            proc_is_music = True
                    except Exception:
                        pass

                    if proc_is_video:
                        continue
                    if proc_is_music:
                        active_music.append(name_str)
                        continue

                    # Dynamic inspection of track metadata (e.g. for browsers or generic players)
                    try:
                        meta = props.Get('org.mpris.MediaPlayer2.Player', 'Metadata')
                        url = str(meta.get('xesam:url', '')).lower()
                        if any(url.endswith(ext) for ext in ('.mp4', '.mkv', '.avi', '.webm', '.mov', '.flv')):
                            continue
                        if any(url.endswith(ext) for ext in ('.mp3', '.flac', '.ogg', '.wav', '.m4a', '.aac', '.opus')):
                            active_music.append(name_str)
                            continue
                        if 'music.youtube.com' in url or 'open.spotify.com' in url or 'soundcloud.com' in url or 'bandcamp.com' in url:
                            active_music.append(name_str)
                            continue

                        # Full music metadata check: album + artist
                        has_artist = bool(meta.get('xesam:artist') or meta.get('xesam:albumArtist'))
                        has_album = bool(meta.get('xesam:album'))
                        if has_artist and has_album and str(meta.get('xesam:album')).strip():
                            active_music.append(name_str)
                            continue
                    except Exception:
                        pass

                except Exception:
                    pass

        except Exception as e:
            print(f"[LinuxAdapter] Error inspecting MPRIS players: {e}", flush=True)

        return active_music

    def pause_music_players(self, player_names: Optional[List[str]] = None) -> List[str]:
        """Pauses the specified MPRIS music players (or all currently playing music players)."""
        if player_names is None:
            player_names = self.get_playing_music_players()
        paused = []
        if not player_names:
            return paused

        try:
            import dbus
            bus = dbus.SessionBus()
            for name in player_names:
                try:
                    obj = bus.get_object(name, '/org/mpris/MediaPlayer2')
                    player_iface = dbus.Interface(obj, 'org.mpris.MediaPlayer2.Player')
                    player_iface.Pause()
                    paused.append(name)
                    print(f"[LinuxAdapter] Paused music player: {name}", flush=True)
                except Exception as e:
                    print(f"[LinuxAdapter] Failed to pause player {name}: {e}", flush=True)
        except Exception as e:
            print(f"[LinuxAdapter] D-Bus error during music pause: {e}", flush=True)

        return paused

    def resume_music_players(self, player_names: List[str]) -> None:
        """Resumes playback on previously paused music players."""
        if not player_names:
            return
        try:
            import dbus
            bus = dbus.SessionBus()
            for name in player_names:
                try:
                    obj = bus.get_object(name, '/org/mpris/MediaPlayer2')
                    props = dbus.Interface(obj, 'org.freedesktop.DBus.Properties')
                    # Only call Play if the player is currently Paused (not already Playing or Stopped)
                    try:
                        status = str(props.Get('org.mpris.MediaPlayer2.Player', 'PlaybackStatus'))
                    except Exception:
                        status = "Paused"
                    if status.strip().lower() == "paused":
                        player_iface = dbus.Interface(obj, 'org.mpris.MediaPlayer2.Player')
                        player_iface.Play()
                        print(f"[LinuxAdapter] Resumed music player: {name}", flush=True)
                    else:
                        print(f"[LinuxAdapter] Player {name} status is '{status}'; skipping Play call.", flush=True)
                except Exception as e:
                    print(f"[LinuxAdapter] Failed to resume player {name}: {e}", flush=True)
        except Exception as e:
            print(f"[LinuxAdapter] D-Bus error during music resume: {e}", flush=True)
