from datetime import UTC, datetime
from time import monotonic_ns

_NS_PER_MS = 1_000_000


def utc_now() -> datetime:
    return datetime.now(UTC)


def monotonic_now_ns() -> int:
    return monotonic_ns()


def elapsed_ms(start_ns: int, now_ns: int) -> int:
    return (now_ns - start_ns) // _NS_PER_MS


def deadline_ns(start_ns: int, timeout_ms: int) -> int:
    if timeout_ms < 0:
        raise ValueError("timeout_ms must be non-negative")
    return start_ns + timeout_ms * _NS_PER_MS


def deadline_reached(deadline: int, now_ns: int) -> bool:
    return now_ns >= deadline


def remaining_seconds(deadline: int, now_ns: int) -> float:
    return max(0, deadline - now_ns) / 1_000_000_000
