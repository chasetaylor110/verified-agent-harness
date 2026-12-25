"""Fail-closed verification primitives for computer-use agents."""

from .core import (
    ActionResult,
    LatencyLedger,
    ReadbackVerifier,
    SharedStop,
    VerificationError,
)

__all__ = [
    "ActionResult",
    "LatencyLedger",
    "ReadbackVerifier",
    "SharedStop",
    "VerificationError",
]
