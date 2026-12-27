"""Low-coupling JSONL event recording and scheduler-overhead sampling."""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator


def mono_ns() -> int:
    return time.monotonic_ns()


@dataclass
class Overhead:
    starts: int = 0
    total_ns: int = 0
    max_ns: int = 0

    def observe(self, elapsed_ns: int) -> None:
        self.starts += 1
        self.total_ns += elapsed_ns
        self.max_ns = max(self.max_ns, elapsed_ns)

    def as_dict(self) -> dict[str, int | float]:
        return {
            "count": self.starts,
            "total_ms": self.total_ns / 1e6,
            "mean_us": (self.total_ns / self.starts / 1000) if self.starts else 0.0,
            "max_ms": self.max_ns / 1e6,
        }


class Telemetry:
    """Thread-safe, append-only JSONL recorder.

    ``enabled=False`` is a no-op useful for the default-off baseline.  The
    writer records a wall and monotonic timestamp for each event; scheduling
    logic should compare monotonic values only.
    """

    def __init__(self, path: str | Path | None = None, *, enabled: bool = True):
        self.enabled = enabled
        self.path = Path(path) if path is not None else None
        self._lock = threading.Lock()
        self._file = None
        self._events: list[dict[str, Any]] = []
        if enabled:
            if self.path is not None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self._file = self.path.open("a", encoding="utf8")
        self.overhead = Overhead()

    def emit(self, event: str, **fields: Any) -> dict[str, Any]:
        msg = {
            "event": event,
            "wall_ns": time.time_ns(),
            "mono_ns": mono_ns(),
            **fields,
        }
        with self._lock:
            self._events.append(msg)
            if self.enabled and self._file is not None:
                self._file.write(
                    json.dumps(msg, ensure_ascii=False, default=str) + "\n"
                )
                self._file.flush()
        return msg

    def record_policy_span(self, elapsed_ns: int) -> None:
        self.overhead.observe(max(0, elapsed_ns))

    @contextmanager
    def span(self, event: str = "policy_span", **fields: Any) -> Iterator[None]:
        t0 = mono_ns()
        try:
            yield
        finally:
            elapsed = mono_ns() - t0
            self.record_policy_span(elapsed)
            if self.enabled:
                self.emit(event, elapsed_ns=elapsed, **fields)

    def flush(self) -> None:
        with self._lock:
            if self._file is not None:
                self._file.flush()

    def close(self) -> None:
        with self._lock:
            if self._file is not None:
                self._file.close()
                self._file = None

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)

    def summary(self) -> dict[str, Any]:
        return {
            "overhead": self.overhead.as_dict(),
            "events": len(self._events),
        }

    def __enter__(self) -> "Telemetry":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()
