import os
import re
from urllib.parse import urlsplit, urlunsplit

from common.errors import DataJourneyError, ErrorCode

_PORT_DEFAULTS = {
    "PLATFORM_PORT": "8000",
    "SUT_REFERENCE_PORT": "8001",
    "SUT_SECONDARY_PORT": "8002",
}
_AUTHORITY = re.compile(r"(?:localhost|127\.0\.0\.1):([1-9][0-9]{0,4})", re.ASCII | re.IGNORECASE)


def configured_ports(*, include_platform: bool = True) -> frozenset[int]:
    ports = set()
    for name, default in _PORT_DEFAULTS.items():
        if name == "PLATFORM_PORT" and not include_platform:
            continue
        value = os.environ.get(name, default)
        if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
            raise ValueError(f"{name} must contain a valid port number")
        ports.add(int(value))
    return frozenset(ports)


def local_target(url: str, allowed_ports: frozenset[int]) -> str:
    rejected = DataJourneyError(ErrorCode.TARGET_NOT_ALLOWED, "Target must use an allowed loopback HTTP address.")
    if not url or any(ord(char) <= 32 or ord(char) == 127 or char in "\\#" for char in url):
        raise rejected
    try:
        parts = urlsplit(url)
    except ValueError:
        raise rejected from None
    authority = _AUTHORITY.fullmatch(parts.netloc)
    if parts.scheme != "http" or authority is None or int(authority[1]) not in allowed_ports:
        raise rejected
    # Use a numeric destination so localhost never needs resolving at connection time.
    return urlunsplit(("http", f"127.0.0.1:{authority[1]}", parts.path, parts.query, ""))
