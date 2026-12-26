#!/usr/bin/env python3
"""
Embedded Headless CLI Host for Antigravity Voice Dictation.

Hosts `agy` inside an invisible GTK3 `Gtk.OffscreenWindow` + `Vte.Terminal` (Vte-2.91)
so keystrokes (F5, Escape, prompt clear) are delivered straight to the PTY via
`feed_child()` and the live viewport is read straight from the VTE buffer:
- ZERO workspace switching
- ZERO X11 focus stealing
- ZERO XTest / xdotool modifier leaks
- ZERO AT-SPI cache/offset bugs

Controlled over a user-only (0600, umask 0077) Unix domain socket protected by an
exclusive flock single-instance lock:
  /run/user/<uid>/antigravity_voice_vte.sock
"""

import fcntl
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from typing import Dict, List, Optional

KEY_SEQUENCES: Dict[str, bytes] = {
    "f5": b"\x1b[15~",
    "escape": b"\x1b",
    # End -> Ctrl+U (kill back) -> Ctrl+A (home) -> Ctrl+K (kill forward)
    "clear": b"\x05\x15\x01\x0b",
    "ctrl_c": b"\x03",
    "enter": b"\r",
}

DEFAULT_COLS = 140
DEFAULT_ROWS = 40
MAX_REQUEST_BYTES = 65536


def _safe_uid() -> int:
    return os.getuid() if hasattr(os, "getuid") else 0


def get_default_socket_path() -> str:
    if hasattr(os, "getuid"):
        run_user = f"/run/user/{os.getuid()}"
        if os.path.isdir(run_user) and os.access(run_user, os.W_OK):
            return os.path.join(run_user, "antigravity_voice_vte.sock")
    return os.path.join(tempfile.gettempdir(), f"antigravity_voice_vte_{_safe_uid()}.sock")


def _get_log_path() -> str:
    cfg_dir = os.path.expanduser("~/.config/antigravity_voice")
    try:
        os.makedirs(cfg_dir, exist_ok=True)
        return os.path.join(cfg_dir, "embedded_cli.log")
    except Exception:
        return os.devnull


def find_agy_binary() -> Optional[str]:
    found = shutil.which("agy")
    if found:
        return found
    for candidate in (
        os.path.expanduser("~/.local/bin/agy"),
        "/usr/local/bin/agy",
        "/usr/bin/agy",
    ):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _kill_pid_group(pid: Optional[int], wait_s: float = 1.2) -> None:
    """Terminates a spawned child process group safely off the GTK main thread (no PID-recycle SIGKILL)."""
    if not pid or pid <= 0:
        return
    try:
        pgid = os.getpgid(pid)
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return
        pgid = None

    deadline = time.monotonic() + wait_s
    still_alive = True
    while time.monotonic() < deadline:
        try:
            # Check zombie state via /proc/<pid>/stat if available so we don't wait on zombies
            stat_path = f"/proc/{pid}/stat"
            if os.path.exists(stat_path):
                with open(stat_path, "r", encoding="utf-8", errors="ignore") as f:
                    parts = f.read().rsplit(")", 1)
                if len(parts) == 2 and parts[1].lstrip().startswith("Z"):
                    still_alive = False
                    break
            os.kill(pid, 0)
        except OSError:
            still_alive = False
            break
        time.sleep(0.05)

    if still_alive:
        try:
            if pgid is not None:
                os.killpg(pgid, signal.SIGKILL)
            else:
                os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


class EmbeddedCliClient:
    """Thread-safe Unix socket client for the embedded VTE host."""

    def __init__(self, socket_path: Optional[str] = None, timeout: float = 1.5):
        self.socket_path = socket_path or get_default_socket_path()
        self.timeout = timeout
        self._start_lock = threading.Lock()
        self._last_spawn_fail = 0.0

    def _request(self, payload: dict, timeout: Optional[float] = None) -> Optional[dict]:
        if not os.path.exists(self.socket_path):
            return None
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout if timeout is not None else self.timeout)
        try:
            sock.connect(self.socket_path)
            raw = (json.dumps(payload) + "\n").encode("utf-8")
            sock.sendall(raw)
            buf = bytearray()
            while len(buf) < 512 * 1024:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in chunk:
                    break
            if not buf:
                return None
            line = buf.split(b"\n", 1)[0]
            resp = json.loads(line.decode("utf-8", errors="replace"))
            return resp if isinstance(resp, dict) else None
        except Exception:
            return None
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def ping(self) -> Optional[dict]:
        resp = self._request({"cmd": "ping"}, timeout=0.4)
        if resp and resp.get("ok"):
            return resp
        return None

    def is_alive(self) -> bool:
        info = self.ping()
        return bool(info and info.get("alive"))

    def is_ready(self) -> bool:
        info = self.ping()
        return bool(info and info.get("alive") and info.get("ready"))

    def get_text(self) -> Optional[str]:
        resp = self._request({"cmd": "get_text"}, timeout=0.8)
        if resp and resp.get("ok"):
            return str(resp.get("text", ""))
        return None

    def get_lines(self) -> Optional[List[str]]:
        resp = self._request({"cmd": "get_text"}, timeout=0.8)
        if resp and resp.get("ok"):
            lines = resp.get("lines")
            if isinstance(lines, list):
                return lines
            return str(resp.get("text", "")).splitlines()
        return None

    def send_keys(self, key: str, data: str = "") -> bool:
        payload = {"cmd": "send_keys", "key": key}
        if data:
            payload["data"] = data
        resp = self._request(payload, timeout=0.8)
        return bool(resp and resp.get("ok"))

    def restart_cli(self) -> bool:
        resp = self._request({"cmd": "restart"}, timeout=3.0)
        return bool(resp and resp.get("ok"))

    def shutdown(self) -> bool:
        resp = self._request({"cmd": "shutdown"}, timeout=1.5)
        return bool(resp and resp.get("ok"))

    def ensure_running(self, wait_ready_s: float = 6.0) -> bool:
        """Single-lock ensure: guarantees server is running and `agy` is alive inside it."""
        with self._start_lock:
            info = self.ping()
            if info and info.get("alive") and not info.get("needs_login"):
                return True
            if info and (not info.get("alive") or info.get("needs_login")):
                self.restart_cli()
                deadline = time.monotonic() + wait_ready_s
                while time.monotonic() < deadline:
                    st = self.ping()
                    if st and st.get("alive") and st.get("ready"):
                        return True
                    if st and st.get("needs_login") and (deadline - time.monotonic()) < (wait_ready_s - 4.0):
                        return False
                    time.sleep(0.08)
                st = self.ping()
                return bool(st and st.get("alive") and not st.get("needs_login"))

            if time.monotonic() - self._last_spawn_fail < 2.0:
                return False

            script_path = os.path.abspath(__file__)
            env = os.environ.copy()
            env.setdefault("DISPLAY", ":0")
            log_path = _get_log_path()
            log_fp = None
            try:
                log_fp = open(log_path, "ab")
                subprocess.Popen(
                    [sys.executable, script_path, "--serve", "--socket", self.socket_path],
                    stdin=subprocess.DEVNULL,
                    stdout=log_fp,
                    stderr=log_fp,
                    env=env,
                    start_new_session=True,
                )
            except Exception as e:
                print(f"[EmbeddedCLI] Failed to launch server: {e}", flush=True)
                self._last_spawn_fail = time.monotonic()
                return False
            finally:
                if log_fp is not None:
                    try:
                        log_fp.close()
                    except Exception:
                        pass

            deadline = time.monotonic() + wait_ready_s
            while time.monotonic() < deadline:
                st = self.ping()
                if st and st.get("alive") and st.get("ready"):
                    return True
                time.sleep(0.08)

            st = self.ping()
            if st and st.get("alive") and not st.get("needs_login"):
                return True
            self._last_spawn_fail = time.monotonic()
            return False


def _open_terminal_for_agy_login() -> bool:
    """Opens a visible OS terminal on top running `agy` so the user can sign in."""
    import shutil
    agy_bin = find_agy_binary() or "agy"
    if sys.platform == "darwin":
        script = f'tell application "Terminal" to do script "{agy_bin}"'
        res = subprocess.run(
            ["osascript", "-e", script, "-e", 'tell application "Terminal" to activate'],
            check=False,
        )
        return res.returncode == 0
    if sys.platform == "win32":
        subprocess.Popen(f'start "" cmd /k "{agy_bin}"', shell=True)
        return True
    # Linux: try native terminal emulators in order
    candidates = [
        ("gnome-terminal", ["gnome-terminal", "--", agy_bin]),
        ("mate-terminal", ["mate-terminal", "-x", agy_bin]),
        ("xfce4-terminal", ["xfce4-terminal", "-x", agy_bin]),
        ("konsole", ["konsole", "-e", agy_bin]),
        ("kitty", ["kitty", agy_bin]),
        ("alacritty", ["alacritty", "-e", agy_bin]),
        ("x-terminal-emulator", ["x-terminal-emulator", "-e", agy_bin]),
        ("xterm", ["xterm", "-e", agy_bin]),
    ]
    for exe, cmd in candidates:
        if shutil.which(exe):
            try:
                subprocess.Popen(cmd, start_new_session=True)
                return True
            except Exception:
                continue
    return False


def _prompt_agy_login_dialog() -> None:
    """Shows a native interactive Yes/No popup offering to launch terminal with `agy`."""
    import shutil
    title = "Sign In Required — Antigravity Voice"
    msg = (
        "Antigravity CLI (agy) needs you to sign in.\n\n"
        "The signed-out background process has been stopped.\n"
        "Open a terminal and run 'agy' now?\n\n"
        "After signing in, press Right Alt again to start dictation."
    )
    accepted = False
    if sys.platform.startswith("linux") and os.environ.get("DISPLAY") and shutil.which("zenity"):
        res = subprocess.run(
            [
                "zenity", "--question",
                f"--title={title}",
                f"--text={msg}",
                "--ok-label=Open Terminal",
                "--cancel-label=Later",
                "--width=400",
            ],
            check=False,
        )
        accepted = (res.returncode == 0)
    else:
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            accepted = bool(messagebox.askyesno(title, msg))
            root.destroy()
        except Exception:
            accepted = False
    if accepted:
        _open_terminal_for_agy_login()


class EmbeddedCliServer:
    """GTK3 OffscreenWindow + Vte.Terminal host controlled over a single-instance Unix socket."""

    def __init__(self, socket_path: str, visible: bool = False):
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Vte", "2.91")
        from gi.repository import Gtk, Vte, GLib

        self.Gtk = Gtk
        self.Vte = Vte
        self.GLib = GLib
        self.socket_path = socket_path
        self.lock_path = f"{socket_path}.lock"
        self._lock_fd: Optional[int] = None
        self.visible = visible
        self.child_pid: Optional[int] = None
        self._spawn_gen = 0
        self.ready = False
        self.needs_login = False
        self._login_notified = False
        self._login_since: Optional[float] = None
        self._stop_event = threading.Event()
        self._server_sock: Optional[socket.socket] = None
        self._respawn_attempts = 0
        self._shutting_down = False
        self._owns_socket = False

        # Suppress noisy VTE GArray deprecation warning from PyGObject get_text_range
        try:
            GLib.log_set_handler("VTE", GLib.LogLevelFlags.LEVEL_WARNING, lambda *a: None)
        except Exception:
            pass

        if self.visible:
            self.win = Gtk.Window(title="Antigravity CLI (Embedded Debug)")
            self.win.connect("delete-event", lambda *a: (self.shutdown_and_quit(), True)[1])
        else:
            self.win = Gtk.OffscreenWindow()

        self.win.set_default_size(1200, 720)
        self.term = Vte.Terminal()
        self.term.set_size(DEFAULT_COLS, DEFAULT_ROWS)
        self.term.set_size_request(1200, 720)
        self.term.set_scrollback_lines(2000)
        self.term.connect("child-exited", self._on_child_exited)
        self.term.connect("contents-changed", self._on_contents_changed)
        self.win.add(self.term)
        self.win.show_all()

    def _acquire_instance_lock(self) -> bool:
        os.makedirs(os.path.dirname(self.lock_path), exist_ok=True)
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            return False
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        self._lock_fd = fd
        return True

    def _release_instance_lock(self) -> None:
        if self._lock_fd is not None:
            try:
                fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
                os.close(self._lock_fd)
            except Exception:
                pass
            self._lock_fd = None

    def _on_contents_changed(self, _term) -> None:
        if not self.ready and self.child_pid and not self.needs_login:
            self._read_text_gtk()

    def _on_child_exited(self, _term, status: int) -> None:
        gen = self._spawn_gen
        print(f"[EmbeddedCLI] Child agy exited with status={status} (gen={gen})", flush=True)
        self.child_pid = None
        self.ready = False
        # Do not auto-respawn while waiting on user login; next Right Alt spawns fresh
        if not self._shutting_down and not self.needs_login:
            delay_s = min(10, 2 ** min(self._respawn_attempts, 3))
            self._respawn_attempts += 1

            def _delayed_respawn(expected_gen: int = gen):
                # Do not respawn if a manual restart already bumped the generation
                if not self._shutting_down and self.child_pid is None and self._spawn_gen == expected_gen:
                    self._spawn_agy_gtk()
                return False

            self.GLib.timeout_add_seconds(delay_s, _delayed_respawn)

    def _build_env(self) -> List[str]:
        env = [f"{k}={v}" for k, v in os.environ.items() if k not in ("TERM", "COLORTERM")]
        env.append("TERM=xterm-256color")
        env.append("COLORTERM=truecolor")
        return env

    def _spawn_agy_gtk(self) -> bool:
        agy_bin = find_agy_binary()
        if not agy_bin:
            print("[EmbeddedCLI] agy binary not found on PATH or ~/.local/bin/agy", flush=True)
            return False

        self._spawn_gen += 1
        my_gen = self._spawn_gen
        self.ready = False
        self.needs_login = False
        self._login_notified = False
        self._login_since = None
        cwd = os.path.expanduser("~")
        try:
            from config import AGY_ARGS
            extra_args = [str(a) for a in AGY_ARGS if str(a).strip()]
        except Exception:
            extra_args = ["--dangerously-skip-permissions", "--mode", "auto"]
        argv = [agy_bin, *extra_args]

        def _on_spawn(_t, pid: int, err, *_args):
            if my_gen != self._spawn_gen or self._shutting_down:
                if pid and pid > 0:
                    threading.Thread(target=_kill_pid_group, args=(pid, 0.8), daemon=True).start()
                return
            if err or not pid or pid <= 0:
                print(f"[EmbeddedCLI] spawn_async error: err={err} pid={pid}", flush=True)
                self.child_pid = None
                return
            self.child_pid = pid
            rows = max(DEFAULT_ROWS, int(self.term.get_row_count()))
            cols = max(DEFAULT_COLS, int(self.term.get_column_count()))
            pty = self.term.get_pty()
            if pty:
                try:
                    pty.set_size(rows, cols)
                except Exception:
                    pass
            print(f"[EmbeddedCLI] Spawned agy pid={pid} gen={my_gen} ({rows}x{cols})", flush=True)

        self.term.spawn_async(
            self.Vte.PtyFlags.DEFAULT,
            cwd,
            argv,
            self._build_env(),
            self.GLib.SpawnFlags.SEARCH_PATH,
            None,
            None,
            -1,
            None,
            _on_spawn,
        )
        return True

    def _read_text_gtk(self) -> str:
        """Reads the live viewport around the cursor (never truncated at scrollback row 0)."""
        try:
            rows = max(1, int(self.term.get_row_count()))
            cols = max(1, int(self.term.get_column_count()))
            try:
                _cur_col, cur_row = self.term.get_cursor_position()
                cur_row = int(cur_row)
            except Exception:
                cur_row = rows
            start_row = max(0, cur_row - rows - 1)
            end_row = cur_row + rows
            end_col = max(0, cols - 1)
            res = self.term.get_text_range(start_row, 0, end_row, end_col, None)
            txt = res[0] if isinstance(res, tuple) else (res or "")
            low = txt.lower()
            has_ready_ui = bool(
                txt
                and self.child_pid
                and "for shortcuts" in low
                and any(ln.strip().startswith(">") for ln in low.splitlines())
            )
            has_login_screen = bool(
                txt
                and self.child_pid
                and not has_ready_ui
                and "you are currently not signed in" in low
                and "select login method" in low
            )
            if has_ready_ui:
                self.ready = True
                self.needs_login = False
                self._login_notified = False
                self._login_since = None
                self._respawn_attempts = 0
            elif has_login_screen:
                now = time.monotonic()
                if self._login_since is None:
                    self._login_since = now
                # Only prompt if the real signed-out screen persists >= 4s without the CLI prompt/footer
                if (now - self._login_since) >= 4.0:
                    self.ready = False
                    self.needs_login = True
                    if not self._login_notified:
                        self._login_notified = True
                        stale_pid = self.child_pid
                        self.child_pid = None
                        self._spawn_gen += 1  # Prevent stale exit callback from respawning
                        print("[EmbeddedCLI] ACTION REQUIRED: Antigravity CLI (agy) is signed out. Stopping stale process and prompting user.", flush=True)
                        if stale_pid:
                            threading.Thread(target=_kill_pid_group, args=(stale_pid, 1.0), daemon=True).start()
                        threading.Thread(target=_prompt_agy_login_dialog, daemon=True).start()
            else:
                self._login_since = None
            return txt
        except Exception as e:
            print(f"[EmbeddedCLI] get_text_range error: {e}", flush=True)
            return ""

    def _run_on_gtk(self, fn, timeout: float = 1.0):
        done = threading.Event()
        box: Dict[str, object] = {}

        def _wrapper():
            try:
                box["result"] = fn()
            except Exception as e:
                box["error"] = str(e)
            finally:
                done.set()
            return False

        self.GLib.idle_add(_wrapper)
        if not done.wait(timeout=timeout):
            return None, "gtk_timeout"
        if "error" in box:
            return None, str(box["error"])
        return box.get("result"), None

    def _handle_request(self, req: dict) -> dict:
        cmd = str(req.get("cmd", "")).strip()

        if cmd == "ping":
            res, err = self._run_on_gtk(
                lambda: {
                    "alive": bool(self.child_pid),
                    "pid": self.child_pid,
                    "ready": self.ready,
                    "needs_login": self.needs_login,
                    "rows": int(self.term.get_row_count()),
                    "cols": int(self.term.get_column_count()),
                },
                timeout=0.5,
            )
            if err:
                return {"ok": False, "error": err}
            return {"ok": True, **res}

        if cmd == "get_text":
            txt, err = self._run_on_gtk(self._read_text_gtk, timeout=0.8)
            if err:
                return {"ok": False, "error": err}
            text = txt or ""
            return {
                "ok": True,
                "alive": bool(self.child_pid),
                "text": text,
                "lines": text.splitlines(),
            }

        if cmd == "send_keys":
            key = str(req.get("key", "")).strip().lower()
            if key == "raw":
                raw_data = str(req.get("data", "")).encode("utf-8", errors="ignore")
            else:
                raw_data = KEY_SEQUENCES.get(key, b"")
            if not raw_data:
                return {"ok": False, "error": f"unknown_key:{key}"}

            def _feed():
                if not self.child_pid:
                    return False
                self.term.feed_child(raw_data)
                return True

            ok, err = self._run_on_gtk(_feed, timeout=0.6)
            if err:
                return {"ok": False, "error": err}
            return {"ok": bool(ok), "alive": bool(self.child_pid)}

        if cmd == "restart":
            # Detach old pid on GTK thread, kill/wait off GTK thread, then spawn fresh child
            def _detach_old():
                old = self.child_pid
                self.child_pid = None
                self.ready = False
                self._spawn_gen += 1
                return old

            old_pid, err = self._run_on_gtk(_detach_old, timeout=0.6)
            if err:
                return {"ok": False, "error": err}
            if old_pid:
                _kill_pid_group(old_pid, wait_s=1.0)
            ok, err = self._run_on_gtk(self._spawn_agy_gtk, timeout=1.0)
            if err:
                return {"ok": False, "error": err}
            return {"ok": bool(ok)}

        if cmd == "shutdown":
            self.GLib.idle_add(self.shutdown_and_quit)
            return {"ok": True}

        return {"ok": False, "error": f"unknown_cmd:{cmd}"}

    def _bind_socket(self) -> bool:
        os.makedirs(os.path.dirname(self.socket_path), exist_ok=True)
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except Exception:
                pass
        old_umask = os.umask(0o077)
        try:
            srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            srv.bind(self.socket_path)
            os.chmod(self.socket_path, 0o600)
            srv.listen(8)
            srv.settimeout(0.5)
            self._server_sock = srv
            self._owns_socket = True
            return True
        except Exception as e:
            print(f"[EmbeddedCLI] Failed to bind socket {self.socket_path}: {e}", flush=True)
            return False
        finally:
            os.umask(old_umask)

    def _serve_socket(self) -> None:
        srv = self._server_sock
        if not srv:
            return
        while not self._stop_event.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _handle_conn(self, conn: socket.socket) -> None:
        conn.settimeout(1.0)
        try:
            buf = bytearray()
            while len(buf) < MAX_REQUEST_BYTES:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in chunk:
                    break
            if not buf:
                return
            line = buf.split(b"\n", 1)[0]
            req = json.loads(line.decode("utf-8", errors="replace"))
            resp = self._handle_request(req if isinstance(req, dict) else {})
            conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
        except Exception as e:
            try:
                conn.sendall((json.dumps({"ok": False, "error": str(e)}) + "\n").encode("utf-8"))
            except Exception:
                pass
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def shutdown_and_quit(self) -> bool:
        if self._shutting_down:
            return False
        self._shutting_down = True
        self._stop_event.set()
        if self._server_sock:
            try:
                self._server_sock.close()
            except Exception:
                pass
        old_pid = self.child_pid
        self.child_pid = None
        self.ready = False
        self._spawn_gen += 1

        def _cleanup_and_exit():
            if old_pid:
                _kill_pid_group(old_pid, wait_s=1.0)
            if self._owns_socket and os.path.exists(self.socket_path):
                try:
                    os.unlink(self.socket_path)
                except Exception:
                    pass
            self._release_instance_lock()
            self.GLib.idle_add(self.Gtk.main_quit)

        threading.Thread(target=_cleanup_and_exit, daemon=True).start()
        return False

    def run(self) -> int:
        if not self._acquire_instance_lock():
            print(f"[EmbeddedCLI] Another instance holds lock {self.lock_path}; exiting.", flush=True)
            return 0
        if not self._bind_socket():
            self._release_instance_lock()
            return 1

        # Async-signal-safe GLib Unix signal handlers
        try:
            self.GLib.unix_signal_add(self.GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.shutdown_and_quit)
            self.GLib.unix_signal_add(self.GLib.PRIORITY_DEFAULT, signal.SIGINT, self.shutdown_and_quit)
        except Exception:
            signal.signal(signal.SIGTERM, lambda *a: self.GLib.idle_add(self.shutdown_and_quit))
            signal.signal(signal.SIGINT, lambda *a: self.GLib.idle_add(self.shutdown_and_quit))

        self._spawn_agy_gtk()
        t = threading.Thread(target=self._serve_socket, daemon=True)
        t.start()
        self.Gtk.main()
        return 0


def _cli_main(argv: List[str]) -> int:
    sock_path = get_default_socket_path()
    visible = "--visible" in argv
    if "--socket" in argv:
        idx = argv.index("--socket")
        if idx + 1 < len(argv):
            sock_path = argv[idx + 1]

    if "--serve" in argv or visible:
        srv = EmbeddedCliServer(sock_path, visible=visible)
        return srv.run()

    client = EmbeddedCliClient(sock_path)
    if "--ping" in argv:
        print(json.dumps(client.ping()))
        return 0 if client.is_alive() else 1
    if "--text" in argv:
        txt = client.get_text()
        if txt is None:
            print("Embedded CLI not running", file=sys.stderr)
            return 1
        print(txt)
        return 0
    if "--send" in argv:
        idx = argv.index("--send")
        key = argv[idx + 1] if idx + 1 < len(argv) else ""
        return 0 if client.send_keys(key) else 1
    if "--shutdown" in argv:
        return 0 if client.shutdown() else 1
    print("Usage: embedded_cli.py [--serve|--visible|--ping|--text|--send <key>|--shutdown] [--socket PATH]")
    return 1


if __name__ == "__main__":
    sys.exit(_cli_main(sys.argv[1:]))
