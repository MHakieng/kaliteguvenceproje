"""Optional, non-persisting LLM policy-draft boundary.

No provider SDK or credential is configured here.  A caller explicitly supplies
an allowed provider callable and permission before the sanitized input can leave
the process.  Returned drafts remain inert until a user submits them through
the existing policy-revision flow.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256

from django.conf import settings
from django.core.exceptions import ValidationError

from .validation import validate_policy_definition

_SENSITIVE_MARKERS = ("authorization", "cookie", "password", "secret", "token", "api_key", "apikey")


class InvalidPolicyDraft(ValueError):
    """Raised when a provider result is outside the existing policy contract."""


class ExternalDataPermissionRequired(PermissionError):
    """Raised before any provider call without explicit user permission."""


@dataclass(frozen=True)
class PolicySuggestionRequest:
    """The entire permitted external input surface for an optional provider."""

    openapi_document: dict
    business_rules: tuple[str, ...]


@dataclass(frozen=True)
class PolicyDraftSuggestion:
    """An inert, validated draft that has not created or activated a revision."""

    definition: dict
    input_digest: str
    requires_explicit_approval: bool = True


def suggest_policy_draft(
    openapi_document: Mapping[str, object],
    business_rules: Sequence[str],
    provider: Callable[[PolicySuggestionRequest], Mapping[str, object]] | None = None,
    *,
    allow_external_data: bool = False,
) -> PolicyDraftSuggestion | None:
    """Return a valid inert draft, or no suggestion while the optional feature is off.

    The function performs no network I/O itself.  It deliberately has no model
    or revision dependency, so a draft cannot activate a policy or influence an
    Oracle PASS/FAIL decision.
    """

    if not settings.LLM_POLICY_SUGGESTIONS_ENABLED or provider is None:
        return None
    if not allow_external_data:
        raise ExternalDataPermissionRequired("Explicit permission is required before sending data to a provider.")
    request = PolicySuggestionRequest(_sanitize_openapi(openapi_document), _business_rules(business_rules))
    definition = dict(provider(request))
    try:
        validate_policy_definition(definition)
    except ValidationError as exc:
        raise InvalidPolicyDraft("Provider returned an invalid policy draft.") from exc
    return PolicyDraftSuggestion(definition=definition, input_digest=_digest(request))


def _business_rules(values: Sequence[str]) -> tuple[str, ...]:
    if not values or any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError("business_rules must contain user-provided non-empty strings.")
    return tuple(values)


def _sanitize_openapi(value: Mapping[str, object]) -> dict:
    if not isinstance(value, Mapping):
        raise TypeError("openapi_document must be a mapping supplied by the user.")
    return _redact(value)


def _redact(value):
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if _sensitive(str(key)) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _sensitive(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(marker in normalized for marker in _SENSITIVE_MARKERS)


def _digest(request: PolicySuggestionRequest) -> str:
    payload = json.dumps(
        {"openapi_document": request.openapi_document, "business_rules": request.business_rules},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    return sha256(payload.encode("utf-8")).hexdigest()
