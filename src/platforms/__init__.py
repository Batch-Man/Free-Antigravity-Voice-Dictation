#!/usr/bin/env python3
"""
Platform Adapter Factory for Antigravity Voice Dictation.
Automatically detects operating system (Linux, Windows, macOS) and returns the appropriate adapter.
"""

import sys
from .base import PlatformAdapter
from .linux import LinuxAdapter
from .windows import WindowsAdapter
from .macos import MacOSAdapter

_adapter_instance = None

def get_platform_adapter(antigravity_window_class: str = "antigravity.Antigravity") -> PlatformAdapter:
    """Returns singleton platform adapter appropriate for the current host OS."""
    global _adapter_instance
    if _adapter_instance is not None:
        return _adapter_instance

    if sys.platform.startswith("linux"):
        _adapter_instance = LinuxAdapter(antigravity_window_class=antigravity_window_class)
    elif sys.platform == "win32":
        _adapter_instance = WindowsAdapter(antigravity_window_class=antigravity_window_class)
    elif sys.platform == "darwin":
        _adapter_instance = MacOSAdapter(antigravity_window_class=antigravity_window_class)
    else:
        # Generic fallback
        _adapter_instance = LinuxAdapter(antigravity_window_class=antigravity_window_class)

    return _adapter_instance
