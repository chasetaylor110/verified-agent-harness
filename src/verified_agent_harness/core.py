"""Small, dependency-free safety primitives for agent actions.

The library deliberately does not control a browser or desktop. It provides
the verification boundary around an action supplied by the caller:

* exact readback before an action is reported successful;
* a shared stop signal with generation fencing, so late callbacks from an
  older run cannot mutate state after Stop; and
* a monotonic latency ledger with median/p95 summaries.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass
from statistics import median
from typing import Callable, Generic, Iterable, Optional, TypeVar

T = TypeVar("T")


class VerificationError(RuntimeError):
    """Raised when an action cannot be verified exactly."""


@dataclass(frozen=True)
class ActionResult(Generic[T]):
    value: T
    generation: int
    verified: bool = True


class SharedStop:
    """Thread-safe stop signal with generation fencing.

    ``stop()`` advances the generation. Work captured under an older
    generation must check :meth:`require_current` before committing any
    mutation or reporting completion. ``reset()`` is explicit and also
    advances the generation, preventing pre-stop callbacks from reviving.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stopped = False
        self._generation = 0

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    @property
    def stopped(self) -> bool:
        with self._lock:
            return self._stopped

    def stop(self) -> int:
        with self._lock:
            self._stopped = True
            self._generation += 1
            return self._generation

    def reset(self) -> int:
        """Explicitly start a new generation after a stop."""
        with self._lock:
            self._stopped = False
            self._generation += 1
            return self._generation

    def require_current(self, generation: int) -> None:
        with self._lock:
            if self._stopped or generation != self._generation:
                raise VerificationError(
                    "stale or stopped generation: "
                    f"captured={generation}, current={self._generation}, "
                    f"stopped={self._stopped}"
                )


class ReadbackVerifier:
    """Run an action and accept it only after exact independent readback."""

    def __init__(self, stop: Optional[SharedStop] = None) -> None:
        self.stop = stop or SharedStop()

    def execute(
        self,
        *,
        expected: T,
        action: Callable[[], object],
        readback: Callable[[], T],
    ) -> ActionResult[T]:
        generation = self.stop.generation
        self.stop.require_current(generation)
        action()
        # A stop during the action invalidates completion reporting. The
        # caller remains responsible for making the underlying action itself
        # interruptible where the platform supports it.
        self.stop.require_current(generation)
        observed = readback()
        self.stop.require_current(generation)
        if observed != expected:
            raise VerificationError(
                f"readback mismatch: expected {expected!r}, observed {observed!r}"
            )
        return ActionResult(value=observed, generation=generation)


class LatencyLedger:
    """Record monotonic durations and report median/p95 honestly."""

    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock
        self._samples_ms: list[float] = []
        self._lock = threading.Lock()

    def record_ms(self, duration_ms: float) -> None:
        if not math.isfinite(duration_ms) or duration_ms < 0:
            raise ValueError("duration_ms must be finite and non-negative")
        with self._lock:
            self._samples_ms.append(float(duration_ms))

    def measure(self, operation: Callable[[], T]) -> T:
        started = self._clock()
        try:
            return operation()
        finally:
            self.record_ms((self._clock() - started) * 1000.0)

    @property
    def samples_ms(self) -> tuple[float, ...]:
        with self._lock:
            return tuple(self._samples_ms)

    def summary(self) -> dict[str, Optional[float] | int]:
        samples = sorted(self.samples_ms)
        if not samples:
            return {"count": 0, "median_ms": None, "p95_ms": None}
        # Nearest-rank p95: deterministic and conservative for small samples.
        rank = max(1, math.ceil(0.95 * len(samples)))
        return {
            "count": len(samples),
            "median_ms": float(median(samples)),
            "p95_ms": float(samples[rank - 1]),
        }


def require_all_verified(results: Iterable[ActionResult[object]]) -> None:
    for result in results:
        if not result.verified:
            raise VerificationError("unverified action result")
