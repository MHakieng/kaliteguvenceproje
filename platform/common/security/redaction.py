import logging
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar

# Diagnostics expose only explicitly approved, non-credential header values.
_VISIBLE_HEADERS = frozenset({"content-type", "content-length", "accept"})
_local_http_active = ContextVar("local_http_active", default=False)


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    return {
        key: value if key.lower() in _VISIBLE_HEADERS else "[REDACTED]"
        for key, value in headers.items()
    }


def _allow_wire_log(record: logging.LogRecord) -> bool:
    return not _local_http_active.get()


@contextmanager
def private_http_exchange():
    # httpx logs full URLs and httpcore's HTTP/1.1 trace includes response headers.
    # These filters suppress only this client's active exchange in the current context.
    for name in ("httpx", "httpcore.connection", "httpcore.http11"):
        logging.getLogger(name).addFilter(_allow_wire_log)
    token = _local_http_active.set(True)
    try:
        yield
    finally:
        _local_http_active.reset(token)
