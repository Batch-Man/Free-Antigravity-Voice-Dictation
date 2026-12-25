"""Real-time typing helpers extracted from main.py."""

import queue
import threading
import time
from typing import Optional


def compute_missing_tail(typed: str, final: str) -> str:
    """Computes the missing tail text to append in real-time typing mode without backspacing.
    Guarantees that already typed sentences/paragraphs are never erased."""
    typed_clean = typed.strip()
    final_clean = final.strip()
    if not final_clean:
        return ""
    if not typed_clean:
        return final_clean

    # 1. Exact prefix match
    if final_clean.startswith(typed_clean):
        tail = final_clean[len(typed_clean):]
    # 2. Substring match
    elif typed_clean in final_clean:
        tail = final_clean.split(typed_clean, 1)[1]
    else:
        # 3. Word-level anchor matching (look for the last 5, 4, 3, 2, or 1 words)
        tail = ""
        words_typed = typed_clean.split()
        matched = False
        for n_words in (5, 4, 3, 2, 1):
            if len(words_typed) >= n_words:
                anchor = " ".join(words_typed[-n_words:])
                idx = final_clean.rfind(anchor)
                if idx != -1:
                    tail = final_clean[idx + len(anchor):]
                    matched = True
                    break
        # 4. Fallback by length
        if not matched:
            if len(final_clean) > len(typed_clean):
                tail = final_clean[len(typed_clean):]
            else:
                return ""

    if tail and not tail.startswith(" ") and not typed.endswith(" "):
        tail = " " + tail
    return tail


class SmoothLiveTyper:
    """Letter-by-letter live typist streaming characters at a fixed target WPM."""

    def __init__(self, target_wpm: int = 210, adapter=None, win_id: Optional[int] = None):
        self.wpm = target_wpm
        self.char_delay = 60.0 / (max(40, self.wpm) * 5.0)
        self.queue: queue.Queue = queue.Queue()
        self.adapter = adapter
        self.win_id = win_id
        self.stop_event = threading.Event()
        self.worker_thread = threading.Thread(target=self._run, daemon=True)
        self.worker_thread.start()

    def enqueue_delta(self, backspaces: int, text: str) -> None:
        if backspaces > 0:
            self.queue.put(('backspace', backspaces))
        for ch in text:
            self.queue.put(('char', ch))

    def _run(self) -> None:
        try:
            from pynput.keyboard import Controller
            kb = Controller()
        except Exception:
            kb = None

        while not self.stop_event.is_set() or not self.queue.empty():
            try:
                op, val = self.queue.get(timeout=0.04)
            except queue.Empty:
                continue

            try:
                q_size = self.queue.qsize()
                if q_size > 15:
                    delay = self.char_delay * 0.35
                elif q_size > 6:
                    delay = self.char_delay * 0.60
                else:
                    delay = self.char_delay

                if op == 'char':
                    if kb:
                        kb.type(val)
                    elif self.adapter:
                        self.adapter.type_text(val, win_id=self.win_id)
                    time.sleep(delay)
                elif op == 'backspace':
                    if self.adapter:
                        self.adapter.backspace(val, win_id=self.win_id)
                    time.sleep(0.02)
            except Exception as e:
                print(f"[SmoothLiveTyper] Error typing: {e}", flush=True)
            finally:
                self.queue.task_done()

    def flush_and_stop(self) -> None:
        """Drains entire remaining buffer into an atomic batch with zero lost chars."""
        self.stop_event.set()
        try:
            from pynput.keyboard import Controller
            kb = Controller()
        except Exception:
            kb = None

        pending_chars = []
        while not self.queue.empty():
            try:
                op, val = self.queue.get_nowait()
                if op == 'char':
                    pending_chars.append(val)
                elif op == 'backspace':
                    if pending_chars:
                        pending_chars.pop()
                    elif self.adapter:
                        self.adapter.backspace(val, win_id=self.win_id)
                self.queue.task_done()
            except Exception:
                break

        if pending_chars:
            batch_text = "".join(pending_chars)
            try:
                if kb:
                    kb.type(batch_text)
                elif self.adapter:
                    self.adapter.type_text(batch_text, win_id=self.win_id)
            except Exception as e:
                print(f"[SmoothLiveTyper] Flush error: {e}", flush=True)

        if self.worker_thread.is_alive():
            self.worker_thread.join(timeout=0.25)
