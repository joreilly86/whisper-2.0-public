"""
Simple CLI spinner for long-running operations.
"""

import itertools
import sys
import threading
import time


class Spinner:
    """A simple CLI spinner that shows elapsed time."""

    FRAMES = ["|", "/", "-", "\\"]

    def __init__(self, message="Processing"):
        self.message = message
        self._stop_event = threading.Event()
        self._thread = None
        self._start_time = None

    def _spin(self):
        for frame in itertools.cycle(self.FRAMES):
            if self._stop_event.is_set():
                break
            elapsed = time.time() - self._start_time
            sys.stdout.write(f"\r{frame} {self.message}... ({elapsed:.0f}s)")
            sys.stdout.flush()
            time.sleep(0.15)

    def start(self):
        self._start_time = time.time()
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def stop(self, final_message=None):
        self._stop_event.set()
        if self._thread:
            self._thread.join()
        elapsed = time.time() - self._start_time
        sys.stdout.write("\r" + " " * 80 + "\r")
        if final_message:
            print(f"{final_message} ({elapsed:.1f}s)")
        sys.stdout.flush()

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.stop()
