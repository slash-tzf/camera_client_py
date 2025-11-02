from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Deque, List, Optional, Tuple

import csv
import time


@dataclass(frozen=True)
class StatsSample:
    timestamp: float  # seconds since epoch
    fps: float
    drop_rate: float


class StatsTracker:
    """Stores historical stats samples, provides rolling windows, and persists to disk."""

    def __init__(self, max_history_seconds: float = 600.0, persist_path: Optional[Path] = None, 
                 persist_batch_size: int = 10) -> None:
        self._max_history_seconds = max_history_seconds
        self._history: Deque[StatsSample] = deque()
        self._persist_path = persist_path
        self._persist_batch_size = persist_batch_size
        self._pending_writes: List[StatsSample] = []
        if self._persist_path:
            self._persist_path.parent.mkdir(parents=True, exist_ok=True)
            if not self._persist_path.exists():
                self._write_header()

    @property
    def history(self) -> List[StatsSample]:
        return list(self._history)

    def add_sample(self, fps: float, drop_rate: float, timestamp: float | None = None) -> None:
        ts = timestamp if timestamp is not None else time.time()
        sample = StatsSample(ts, fps, drop_rate)
        self._history.append(sample)
        self._trim()
        self._queue_persist(sample)

    def window(self, seconds: float) -> List[StatsSample]:
        cutoff = time.time() - seconds
        return [sample for sample in self._history if sample.timestamp >= cutoff]

    def _trim(self) -> None:
        cutoff = time.time() - self._max_history_seconds
        while self._history and self._history[0].timestamp < cutoff:
            self._history.popleft()

    def as_series(self) -> Tuple[List[float], List[float], List[float]]:
        timestamps = [sample.timestamp for sample in self._history]
        fps_values = [sample.fps for sample in self._history]
        drop_values = [sample.drop_rate for sample in self._history]
        return timestamps, fps_values, drop_values

    # ------------------------------------------------------------------ internals
    def _queue_persist(self, sample: StatsSample) -> None:
        if not self._persist_path:
            return
        self._pending_writes.append(sample)
        if len(self._pending_writes) >= self._persist_batch_size:
            self._flush_pending_writes()

    def _flush_pending_writes(self) -> None:
        if not self._persist_path or not self._pending_writes:
            return
        with self._persist_path.open("a", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            for sample in self._pending_writes:
                writer.writerow([f"{sample.timestamp:.6f}", f"{sample.fps:.4f}", f"{sample.drop_rate:.4f}"])
        self._pending_writes.clear()

    def _persist(self, sample: StatsSample) -> None:
        """Legacy method for immediate write - kept for compatibility."""
        if not self._persist_path:
            return
        with self._persist_path.open("a", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow([f"{sample.timestamp:.6f}", f"{sample.fps:.4f}", f"{sample.drop_rate:.4f}"])

    def _write_header(self) -> None:
        if not self._persist_path:
            return
        with self._persist_path.open("w", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow(["timestamp", "fps", "drop_rate"])

    def flush(self) -> None:
        """Flush any pending writes to disk."""
        self._flush_pending_writes()
