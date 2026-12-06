"""File access that waits out Windows sharing violations while another thread or process replaces the file."""
from __future__ import annotations

import time


def retry_while_busy(action, attempts: int = 100, delay_seconds: float = 0.02):
    """Windows refuses to open or replace a file for the moment another process replaces it (sharing violation,
    PermissionError); retry for up to about 2 s. Elsewhere the first try succeeds."""
    for attempt in range(attempts):
        try:
            return action()
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay_seconds)
