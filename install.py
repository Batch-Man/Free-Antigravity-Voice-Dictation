#!/usr/bin/env python3
"""
Universal Cross-Platform Installer for Antigravity Voice Dictation.
Automatically detects operating system (Linux, Windows, macOS) and installs/starts
the daemon as a native background service.
"""

import sys
import os
import platform
import subprocess
import shutil

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(PROJECT_ROOT, "src")
MAIN_PY = os.path.join(SRC_DIR, "main.py")
CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
EXAMPLE_CONFIG = os.path.join(CONFIG_DIR, "config.example.json")

def print_banner():
    print("=" * 65)
    print(" Antigravity Voice Dictation - Universal Cross-Platform Installer")
    print("=" * 65)
    print(f" Detected Host OS : {platform.system()} ({platform.release()})")
    print(f" Python Executable: {sys.executable}")
    print(f" Project Directory: {PROJECT_ROOT}")
    print("=" * 65)

def find_agy_binary():
    """Returns path to Google Antigravity CLI (`agy`) if installed, else None."""
    found = shutil.which("agy")
    if found:
        return found
    for candidate in (
        os.path.expanduser("~/.local/bin/agy"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\antigravity\agy.exe"),
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


def prompt_yes_no(title, message):
    """Shows a native Yes/No dialog when a display is available, else terminal prompt."""
    os_type = platform.system()
    if os_type == "Linux" and os.environ.get("DISPLAY") and shutil.which("zenity"):
        res = subprocess.run(
            ["zenity", "--question", "--title", title, "--text", message, "--ok-label=Yes", "--cancel-label=No"],
            check=False,
        )
        return res.returncode == 0
    if os.environ.get("DISPLAY") or os_type in ("Windows", "Darwin"):
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            answer = messagebox.askyesno(title, message)
            root.destroy()
            return bool(answer)
        except Exception:
            pass
    try:
        resp = input(f"\n{message} [y/N]: ").strip().lower()
        return resp in ("y", "yes")
    except EOFError:
        return False


def check_and_install_agy():
    print("\n[1/4] Checking Google Antigravity CLI (agy)...")
    agy_path = find_agy_binary()
    if agy_path:
        print(f"  [PASS] Found agy at {agy_path}")
        return True

    print("  [MISSING] Google Antigravity CLI (agy) is required but not installed.")
    approved = prompt_yes_no(
        "Install Antigravity CLI?",
        "Google Antigravity CLI (agy) is required for voice dictation.\n\nInstall it now from antigravity.google?",
    )
    if not approved:
        print("  [SKIPPED] Please install Antigravity CLI later before starting dictation.")
        return False

    os_type = platform.system()
    if os_type in ("Linux", "Darwin"):
        res = subprocess.run(
            ["bash", "-c", "curl -fsSL https://antigravity.google/cli/install.sh | bash"],
            check=False,
        )
    elif os_type == "Windows":
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "irm https://antigravity.google/cli/install.ps1 | iex"],
            check=False,
        )
    else:
        print(f"  [WARNING] Unsupported OS for auto-install: {os_type}")
        return False

    if res.returncode == 0 and find_agy_binary():
        print("  [INSTALLED] Antigravity CLI installed. Run `agy` once to sign in with Google.")
        return True

    print("  [WARNING] Antigravity CLI install did not complete cleanly. Install manually from https://antigravity.google.")
    return False


def check_python_dependencies():
    print("\n[2/4] Checking Python dependencies...")
    required_packages = ["pynput", "pyperclip"]
    for pkg in required_packages:
        try:
            __import__(pkg)
            print(f"  [PASS] {pkg}")
        except ImportError:
            print(f"  [!] Installing missing package: {pkg}...")
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", pkg], check=False)


def setup_configuration():
    print("\n[3/4] Setting up configuration...")
    user_config_dir = os.path.expanduser("~/.config/antigravity_voice")
    os.makedirs(user_config_dir, exist_ok=True)
    user_config_file = os.path.join(user_config_dir, "config.json")
    if not os.path.exists(user_config_file):
        if os.path.exists(EXAMPLE_CONFIG):
            shutil.copy(EXAMPLE_CONFIG, user_config_file)
            print(f"  [CREATED] {user_config_file} from template.")
        else:
            print("  [WARNING] config/config.example.json not found.")
    else:
        print(f"  [PASS] {user_config_file} already exists.")
    print("  [NOTE] ~/.bashrc is left untouched; `agy_args` are applied automatically from config.")


def install_linux_service():
    print("\n[4/4] Installing Linux Systemd User Service...")
    service_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(service_dir, exist_ok=True)
    service_file = os.path.join(service_dir, "antigravity_voice.service")

    service_content = f"""[Unit]
Description=Free Antigravity Voice Dictation Daemon
After=graphical-session.target

[Service]
Type=simple
Environment=DISPLAY=:0
Environment=XAUTHORITY=%h/.Xauthority
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONUNBUFFERED=1
ExecStart={sys.executable} -u {MAIN_PY} --daemon
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
"""
    with open(service_file, "w", encoding="utf-8") as f:
        f.write(service_content)

    print(f"  [WRITTEN] {service_file}")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "enable", "antigravity_voice.service"], check=False)
    subprocess.run(["systemctl", "--user", "restart", "antigravity_voice.service"], check=False)

    status = subprocess.check_output(["systemctl", "--user", "is-active", "antigravity_voice.service"]).decode().strip()
    print(f"  [SUCCESS] Systemd Service Status: {status}")
    print("  Logs: journalctl --user -u antigravity_voice.service -f")

def install_windows_service():
    print("\n[3/3] Installing Windows Background Service & Startup Task...")
    python_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(python_dir, "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable

    # 1. Register Task Scheduler task running on logon
    task_name = "AntigravityVoiceDictation"
    tr_command = f'"{pythonw}" "{MAIN_PY}" --daemon'
    cmd = [
        "schtasks", "/create", "/tn", task_name,
        "/tr", tr_command,
        "/sc", "onlogon",
        "/f"
    ]
    res = subprocess.run(cmd, check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode == 0:
        print(f"  [SUCCESS] Registered Windows Task Scheduler task: {task_name}")
    else:
        print(f"  [NOTE] Task Scheduler creation notice: {res.stderr.decode().strip()}")

    # 2. Register Windows Startup Shortcut (fallback / user-friendly)
    appdata = os.environ.get("APPDATA", os.path.expanduser("~\\AppData\\Roaming"))
    startup_dir = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
    if os.path.exists(startup_dir):
        shortcut_path = os.path.join(startup_dir, "AntigravityVoice.lnk")
        ps_script = f'''
        $WshShell = New-Object -ComObject WScript.Shell
        $Shortcut = $WshShell.CreateShortcut("{shortcut_path}")
        $Shortcut.TargetPath = "{pythonw}"
        $Shortcut.Arguments = '"{MAIN_PY}" --daemon'
        $Shortcut.WorkingDirectory = "{PROJECT_ROOT}"
        $Shortcut.Description = "Antigravity Voice Dictation Background Daemon"
        $Shortcut.Save()
        '''
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=False)
        print(f"  [SUCCESS] Registered Windows Startup shortcut: {shortcut_path}")

    # 3. Start daemon process immediately
    subprocess.Popen([pythonw, MAIN_PY, "--daemon"], cwd=PROJECT_ROOT)
    print(f"  [SUCCESS] Antigravity Voice Daemon started in background via {os.path.basename(pythonw)}.")

def install_macos_service():
    print("\n[3/3] Installing macOS LaunchAgent Daemon...")
    launch_agents_dir = os.path.expanduser("~/Library/LaunchAgents")
    os.makedirs(launch_agents_dir, exist_ok=True)
    plist_path = os.path.join(launch_agents_dir, "com.antigravity.voice.plist")

    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.antigravity.voice</string>
    <key>ProgramArguments</key>
    <array>
        <string>{sys.executable}</string>
        <string>{MAIN_PY}</string>
        <string>--daemon</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardErrorPath</key>
    <string>/tmp/antigravity_voice.err</string>
    <key>StandardOutPath</key>
    <string>/tmp/antigravity_voice.log</string>
</dict>
</plist>
"""
    with open(plist_path, "w", encoding="utf-8") as f:
        f.write(plist_content)

    print(f"  [WRITTEN] {plist_path}")
    subprocess.run(["launchctl", "unload", "-w", plist_path], check=False, stderr=subprocess.DEVNULL)
    subprocess.run(["launchctl", "load", "-w", plist_path], check=False)
    print(f"  [SUCCESS] Loaded LaunchAgent into launchctl.")
    print("  Logs: tail -f /tmp/antigravity_voice.log")

def main():
    print_banner()
    check_and_install_agy()
    check_python_dependencies()
    setup_configuration()

    os_type = platform.system()
    if os_type == "Linux":
        install_linux_service()
    elif os_type == "Windows":
        install_windows_service()
    elif os_type == "Darwin":
        install_macos_service()
    else:
        print(f"\n[!] Unsupported OS: {os_type}. You can run the daemon manually with:")
        print(f"    python3 {MAIN_PY} --daemon")

    print("\n" + "=" * 65)
    print(" Installation Complete!")
    print(" Shortcuts:")
    print("   - Right Alt / Alt + Shift  : Dictate & paste into active text box")
    print("   - Right Ctrl (listening)   : Finish & paste immediately")
    print("   - Ctrl + Alt               : Live typing under cursor")
    print("   - Super + Alt / Ctrl+Alt+N : Save a quick voice note")
    print("   - Ctrl + Alt + M           : Mute / unmute mic")
    print("   - Escape (listening)       : Cancel silently (keeps history)")
    print("   - Ctrl + Shift + S         : Open Settings & Recent Prompts")
    print(" First time? Run `agy` once in a terminal to sign in with Google.")
    print("=" * 65)

if __name__ == "__main__":
    main()
