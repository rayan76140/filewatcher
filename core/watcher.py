#!/usr/bin/env python3
"""
FileWatcher - Core Engine
Watches directories for file system events using os.stat polling.
Pure stdlib, no inotify dependency.
"""

import os
import time
import hashlib
import threading
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Optional
from enum import Enum

# ── Event types ───────────────────────────────────────────────────────────────

class EventType(Enum):
    CREATED  = "CREATED"
    MODIFIED = "MODIFIED"
    DELETED  = "DELETED"
    MOVED    = "MOVED"

# ── Event ─────────────────────────────────────────────────────────────────────

@dataclass
class FileEvent:
    event_type: EventType
    path:       str
    size_bytes: int        = 0
    checksum:   str        = ""
    timestamp:  str        = field(default_factory=lambda: datetime.now().isoformat())
    extension:  str        = ""
    is_dir:     bool       = False

    def __post_init__(self):
        self.extension = os.path.splitext(self.path)[1].lower()

    def __str__(self):
        return (f"[{self.event_type.value:<8}] {self.path}"
                f"  ({self.size_bytes} bytes)  {self.timestamp}")

# ── Snapshot of a file ────────────────────────────────────────────────────────

@dataclass
class FileSnapshot:
    path:    str
    mtime:   float
    size:    int
    is_dir:  bool
    checksum: str = ""

# ── Watcher ───────────────────────────────────────────────────────────────────

class FileWatcher:
    """
    Polls a set of directories and fires callbacks on file system events.
    Supports recursive watching, extension filtering, and checksum verification.
    """

    def __init__(
        self,
        paths:       list[str],
        recursive:   bool           = True,
        interval:    float          = 1.0,
        extensions:  Optional[list] = None,
        checksums:   bool           = False,
        ignore_dirs: list[str]      = None,
    ):
        self.paths       = [os.path.abspath(p) for p in paths]
        self.recursive   = recursive
        self.interval    = interval
        self.extensions  = [e.lower() for e in extensions] if extensions else None
        self.checksums   = checksums
        self.ignore_dirs = ignore_dirs or [".git", "__pycache__", ".idea", "node_modules"]

        self._snapshots:  dict[str, FileSnapshot] = {}
        self._callbacks:  list[Callable[[FileEvent], None]] = []
        self._running     = threading.Event()
        self._thread:     Optional[threading.Thread] = None
        self._events:     list[FileEvent] = []
        self._lock        = threading.Lock()

        self.logger = logging.getLogger("filewatcher")

    # ── Public API ────────────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[FileEvent], None]):
        """Register a callback for all events."""
        self._callbacks.append(callback)
        return self

    def start(self):
        """Start watching in a background thread."""
        self._take_snapshot()
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.logger.info("FileWatcher started — watching %d path(s)", len(self.paths))

    def stop(self):
        """Stop the watcher."""
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=5)
        self.logger.info("FileWatcher stopped.")

    def get_events(self) -> list[FileEvent]:
        with self._lock:
            return list(self._events)

    def clear_events(self):
        with self._lock:
            self._events.clear()

    # ── Internal ──────────────────────────────────────────────────────────────

    def _loop(self):
        while self._running.is_set():
            try:
                self._poll()
            except Exception as e:
                self.logger.error("Poll error: %s", e)
            time.sleep(self.interval)

    def _take_snapshot(self):
        """Build initial state of all watched files."""
        self._snapshots = {}
        for path in self.paths:
            self._scan_dir(path, initial=True)

    def _scan_dir(self, root: str, initial: bool = False):
        """Recursively scan a directory and update snapshots."""
        if not os.path.exists(root):
            return
        entries = self._walk(root)
        for fpath in entries:
            snap = self._make_snapshot(fpath)
            if snap:
                self._snapshots[fpath] = snap

    def _poll(self):
        """Compare current state to snapshot and fire events."""
        current: dict[str, FileSnapshot] = {}

        for root in self.paths:
            for fpath in self._walk(root):
                snap = self._make_snapshot(fpath)
                if snap:
                    current[fpath] = snap

        old_keys = set(self._snapshots)
        new_keys = set(current)

        # Deleted
        for path in old_keys - new_keys:
            old = self._snapshots[path]
            self._fire(FileEvent(
                event_type=EventType.DELETED,
                path=path,
                size_bytes=old.size,
                is_dir=old.is_dir,
            ))

        # Created
        for path in new_keys - old_keys:
            snap = current[path]
            self._fire(FileEvent(
                event_type=EventType.CREATED,
                path=path,
                size_bytes=snap.size,
                checksum=snap.checksum,
                is_dir=snap.is_dir,
            ))

        # Modified
        for path in old_keys & new_keys:
            old = self._snapshots[path]
            new = current[path]
            changed = (new.mtime != old.mtime or new.size != old.size)
            if changed and self.checksums:
                changed = new.checksum != old.checksum
            if changed:
                self._fire(FileEvent(
                    event_type=EventType.MODIFIED,
                    path=path,
                    size_bytes=new.size,
                    checksum=new.checksum,
                    is_dir=new.is_dir,
                ))

        self._snapshots = current

    def _walk(self, root: str) -> list[str]:
        """Return all file paths under root (recursive or not)."""
        results = []
        if not os.path.exists(root):
            return results

        if os.path.isfile(root):
            return [root] if self._should_watch(root) else []

        try:
            entries = os.scandir(root)
        except PermissionError:
            return results

        for entry in entries:
            if entry.is_dir(follow_symlinks=False):
                if entry.name in self.ignore_dirs:
                    continue
                if self.recursive:
                    results.extend(self._walk(entry.path))
            else:
                if self._should_watch(entry.path):
                    results.append(entry.path)

        return results

    def _should_watch(self, path: str) -> bool:
        if self.extensions is None:
            return True
        return os.path.splitext(path)[1].lower() in self.extensions

    def _make_snapshot(self, path: str) -> Optional[FileSnapshot]:
        try:
            st = os.stat(path)
            checksum = ""
            if self.checksums and os.path.isfile(path) and st.st_size < 10 * 1024 * 1024:
                checksum = self._md5(path)
            return FileSnapshot(
                path=path,
                mtime=st.st_mtime,
                size=st.st_size,
                is_dir=os.path.isdir(path),
                checksum=checksum,
            )
        except (OSError, PermissionError):
            return None

    def _md5(self, path: str) -> str:
        h = hashlib.md5()
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
        except OSError:
            return ""
        return h.hexdigest()

    def _fire(self, event: FileEvent):
        with self._lock:
            self._events.append(event)
        self.logger.info("%s", event)
        for cb in self._callbacks:
            try:
                cb(event)
            except Exception as e:
                self.logger.error("Callback error: %s", e)
