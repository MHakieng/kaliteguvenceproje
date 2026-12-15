"""Small, deterministic redaction boundary for persisted evidence payloads."""

from collections.abc import Mapping

_SENSITIVE_KEYS = frozenset({
    "authorization", "auth", "auth_env_key", "cookie", "email", "email_fake", "password", "secret", "token",
})
_PERSONAL_KEYS = frozenset({"display_name", "name"})


def redact_payload(value):
    """Return a JSON-compatible copy without credentials or profile identifiers."""

    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if _sensitive_key(str(key)) else redact_payload(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_payload(item) for item in value]
    return value


def _sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in _SENSITIVE_KEYS | _PERSONAL_KEYS or any(
        marker in normalized for marker in ("token", "secret", "password", "authorization")
    )
