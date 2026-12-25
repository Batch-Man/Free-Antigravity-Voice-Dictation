#!/usr/bin/env python3
"""
Ultra-low-CPU live microphone RMS level monitor.
Uses `parec` (8 kHz mono s16le) + stdlib `audioop.rms` (zero numpy dependency).
Active strictly while the HUD is listening and unmuted.
"""

import audioop
import subprocess
import threading


class MicLevelMonitor:
    """Streams lightweight 40 ms audio chunks to drive reactive HUD waveform bars."""

    def __init__(self, noise_floor: float = 180.0, full_scale: float = 3600.0):
        self._noise_floor = noise_floor
        self._full_scale = full_scale
        self._proc = None
        self._thread = None
        self._stop = threading.Event()
        self._level = 0.0
        self._active = False

    @property
    def level(self) -> float:
        return self._level

    def start(self) -> None:
        if self._active:
            return
        self._active = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not self._active:
            return
        self._active = False
        self._stop.set()
        proc = self._proc
        self._proc = None
        if proc:
            try:
                proc.terminate()
            except Exception:
                pass
        self._level = 0.0

    def _run(self) -> None:
        try:
            proc = subprocess.Popen(
                ["parec", "--format=s16le", "--rate=8000", "--channels=1", "--latency-msec=40"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            self._proc = proc
            chunk_bytes = 640  # 320 samples = 40 ms @ 8 kHz mono s16le
            while not self._stop.is_set():
                data = proc.stdout.read(chunk_bytes)
                if not data:
                    break
                rms = audioop.rms(data, 2)
                norm = min(1.0, max(0.0, (rms - self._noise_floor) / self._full_scale))
                # Fast attack, smooth decay
                if norm > self._level:
                    self._level = self._level * 0.35 + norm * 0.65
                else:
                    self._level = self._level * 0.80 + norm * 0.20
        except Exception:
            pass
        finally:
            proc = self._proc
            self._proc = None
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=0.3)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            self._level = 0.0
            self._active = False
