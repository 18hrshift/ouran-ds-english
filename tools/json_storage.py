"""Small, process-safe helpers for editing the translation JSON files.

Writers take an advisory lock on a sidecar file for the entire read-modify-
write operation.  The JSON itself is replaced atomically, so readers never
observe a partially-written document.
"""

from __future__ import annotations

from contextlib import contextmanager
import errno
import hashlib
import json
import os
import tempfile
import time
from typing import Callable, TypeVar


T = TypeVar("T")

if os.name == "nt":
    import msvcrt
else:
    import fcntl


@contextmanager
def _lock(path: str):
    """Hold the per-document lock shared by all review-server writers."""
    # Keep persistent lock files out of the translation directory.  A digest
    # makes the name safe and stable across separate review-server processes.
    digest = hashlib.sha256(os.path.normcase(os.path.abspath(path)).encode("utf-8")).hexdigest()
    lock_path = os.path.join(tempfile.gettempdir(), f"ouran-review-{digest}.lock")
    with open(lock_path, "a+b") as lock_file:
        if os.name == "nt":
            # Windows supports locking past EOF. Initializing the byte first
            # races with another writer that has already locked the file.
            lock_file.seek(0)
            while True:
                try:
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    time.sleep(0.01)
        else:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _write_atomic(path: str, data: dict, encoding: str) -> None:
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, temp_path = tempfile.mkstemp(prefix=".tmp-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as output:
            json.dump(data, output, ensure_ascii=False, indent=4)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp_path, path)
        # Persist the rename itself on filesystems where directory fsync works.
        try:
            directory_fd = os.open(directory, os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except (OSError, AttributeError):
            pass
    except Exception:
        try:
            os.unlink(temp_path)
        except FileNotFoundError:
            pass
        raise


def read_json(path: str, encoding: str) -> dict:
    """Read a stable document while coordinating with review-server writers."""
    with _lock(path):
        with open(path, encoding=encoding) as source:
            return json.load(source)


def update_json(path: str, encoding: str, mutate: Callable[[dict], T]) -> T:
    """Atomically apply ``mutate`` to the latest document and save its result.

    ``mutate`` runs while the lock is held.  Keep it local and fast; network
    work should happen before this function, followed by a version check.
    """
    with _lock(path):
        with open(path, encoding=encoding) as source:
            data = json.load(source)
        result = mutate(data)
        _write_atomic(path, data, encoding)
        return result
