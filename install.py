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

def check_python_dependencies():
    print("\n[1/3] Checking Python dependencies...")
    required_packages = ["pynput", "websockets", "pyperclip"]
    for pkg in required_packages:
        try:
            __import__(pkg)
            print(f"  [PASS] {pkg}")
        except ImportError:
            print(f"  [!] Installing missing package: {pkg}...")
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", pkg], check=False)

def setup_bashrc_prerequisite():
    """Ensures user's ~/.bashrc sets the terminal window title to 'Antigravity CLI' when running agy."""
    bashrc_path = os.path.expanduser("~/.bashrc")
    if not os.path.exists(bashrc_path):
        return

    try:
        with open(bashrc_path, "r", encoding="utf-8") as f:
            content = f.read()

        if "Antigravity CLI" in content:
            print("  [PASS] ~/.bashrc already configured for 'Antigravity CLI' terminal title matching.")
            return

        snippet = """
# Antigravity Voice Dictation: Terminal Title Window Matcher
unalias agy 2>/dev/null
agy() {
    printf '\\033]0;%s\\007' "Antigravity CLI"
    [ -n "$TMUX" ] && printf '\\033k%s\\033\\\\' "Antigravity CLI"
    command agy "$@"
}
"""
        with open(bashrc_path, "a", encoding="utf-8") as f:
            f.write(snippet)
        print("  [ADDED] Configured 'agy' function in ~/.bashrc to auto-set window title to 'Antigravity CLI'.")
    except Exception as e:
        print(f"  [WARNING] Could not update ~/.bashrc: {e}")

def setup_configuration():
    print("\n[2/4] Setting up configuration & shell prerequisites...")
    setup_bashrc_prerequisite()
    if not os.path.exists(CONFIG_FILE):
        if os.path.exists(EXAMPLE_CONFIG):
            shutil.copy(EXAMPLE_CONFIG, CONFIG_FILE)
            print(f"  [CREATED] config/config.json from template.")
        else:
            print(f"  [WARNING] config.example.json not found.")
    else:
        print(f"  [PASS] config/config.json already exists.")

def install_linux_service():
    print("\n[3/3] Installing Linux Systemd User Service...")
    service_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(service_dir, exist_ok=True)
    service_file = os.path.join(service_dir, "antigravity_voice.service")

    service_content = f"""[Unit]
Description=Antigravity Voice Global Hotkey Daemon (Right Alt: Native Dictation | Ctrl+Left: Google Docs STT)
After=graphical-session.target

[Service]
Type=simple
Environment=DISPLAY=:0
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
    print(" Hotkeys Active:")
    print("   - [Right Alt]            : Direct Antigravity CLI Dictation + Audio Ducking")
    print("   - [Right Ctrl + R Alt]   : Universal Dictation Bridge (Any App -> Auto-Paste)")
    print("   - [Right Shift + R Alt]  : Quick Recall Selector (Last 5 prompts -> 1-Key Paste)")
    print("   - [Right Shift + R Ctrl] : Preferences & About Dashboard")
    print("=" * 65)

if __name__ == "__main__":
    main()
