#!/usr/bin/env python3
"""
Universal Cross-Platform Uninstaller for Antigravity Voice Dictation.
Stops and unregisters the background service on Linux, Windows, or macOS.
"""

import sys
import os
import platform
import subprocess

def uninstall_linux():
    print("Stopping and disabling Linux systemd service...")
    subprocess.run(["systemctl", "--user", "stop", "antigravity_voice.service"], check=False)
    subprocess.run(["systemctl", "--user", "disable", "antigravity_voice.service"], check=False)
    service_file = os.path.expanduser("~/.config/systemd/user/antigravity_voice.service")
    if os.path.exists(service_file):
        os.remove(service_file)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    print("  [SUCCESS] Systemd service removed.")

def uninstall_windows():
    print("Stopping and removing Windows service & startup shortcuts...")
    # 1. Stop and remove Task Scheduler task
    subprocess.run(["schtasks", "/end", "/tn", "AntigravityVoiceDictation"], check=False, stderr=subprocess.DEVNULL)
    subprocess.run(["schtasks", "/delete", "/tn", "AntigravityVoiceDictation", "/f"], check=False, stderr=subprocess.DEVNULL)

    # 2. Remove Startup shortcut
    appdata = os.environ.get("APPDATA", os.path.expanduser("~\\AppData\\Roaming"))
    shortcut = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "AntigravityVoice.lnk")
    if os.path.exists(shortcut):
        try:
            os.remove(shortcut)
        except Exception:
            pass

    # 3. Kill running pythonw instance of main.py
    cmd = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*Antigravity_Voice_Dictation*main.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], check=False, stderr=subprocess.DEVNULL)
    print("  [SUCCESS] Windows tasks, shortcuts, and processes removed.")

def uninstall_macos():
    print("Stopping and removing macOS LaunchAgent...")
    plist_path = os.path.expanduser("~/Library/LaunchAgents/com.antigravity.voice.plist")
    if os.path.exists(plist_path):
        subprocess.run(["launchctl", "unload", "-w", plist_path], check=False)
        try:
            os.remove(plist_path)
        except Exception:
            pass
    print("  [SUCCESS] LaunchAgent removed.")

def main():
    print("=" * 65)
    print(" Antigravity Voice Dictation - Universal Uninstaller")
    print("=" * 65)

    os_type = platform.system()
    if os_type == "Linux":
        uninstall_linux()
    elif os_type == "Windows":
        uninstall_windows()
    elif os_type == "Darwin":
        uninstall_macos()
    else:
        print(f"Unknown OS: {os_type}")

    # Remove temporary state files
    import tempfile
    for name in ["antigravity_voice_state.json", "google_docs_stt_state.json", "antigravity_voice_daemon.lock"]:
        p1 = os.path.join(tempfile.gettempdir(), name)
        if os.path.exists(p1):
            try: os.remove(p1)
            except Exception: pass
        if hasattr(os, "getuid"):
            p2 = f"/run/user/{os.getuid()}/{name}"
            if os.path.exists(p2):
                try: os.remove(p2)
                except Exception: pass

    print("=" * 65)
    print(" Uninstallation Complete. All background services removed.")
    print("=" * 65)

if __name__ == "__main__":
    main()
