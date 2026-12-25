"""One writer per DATA_FILE: an exclusive lock held for the life of the process."""
from __future__ import annotations

from pathlib import Path

_HELD: list = []  # keeps the lock files open until the process exits


def single_instance_lock(data_file: str):
    """Return an open lock handle, or None when another process already holds DATA_FILE.lock.

    Returns True where fcntl is missing (Windows): the check is skipped there.
    """
    if not data_file:
        return None
    try:
        import fcntl  # POSIX only
    except ImportError:
        return True
    path = Path(data_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(str(path) + ".lock", "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    _HELD.append(handle)
    return handle
