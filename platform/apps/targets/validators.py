import re
from urllib.parse import urlsplit

from common.errors import DataJourneyError
from common.security.targets import configured_ports, local_target
from django.core.exceptions import ValidationError

_OPERATIONS = {"create", "read", "update", "delete", "health", "capabilities"}
_ENDPOINT_PATH = re.compile(r"/(?:[A-Za-z0-9._~-]|/|\{(?:id|entity_id|member_id)\})*", re.ASCII)


def canonical_base_url(value: str) -> str:
    try:
        target = local_target(value, configured_ports(include_platform=False))
    except DataJourneyError as exc:
        raise ValidationError(str(exc), code=exc.code.value) from None
    except ValueError:
        raise ValidationError("Local target ports are not configured correctly.", code="INVALID_TARGET_PORTS") from None

    parts = urlsplit(target)
    if parts.path not in ("", "/") or "?" in value:
        raise ValidationError("Enter a base URL without an endpoint path or query.", code="TARGET_NOT_ALLOWED")
    return f"{parts.scheme}://{parts.netloc}"


def validate_base_url(value: str) -> None:
    canonical_base_url(value)


def validate_endpoint_paths(value: dict) -> None:
    if not isinstance(value, dict) or value.keys() - _OPERATIONS:
        raise ValidationError("Use supported operations mapped to endpoint paths.")
    for path in value.values():
        if (
            not isinstance(path, str)
            or not _ENDPOINT_PATH.fullmatch(path)
            or "//" in path
            or any(part in (".", "..") for part in path.split("/"))
        ):
            raise ValidationError("Use local absolute paths without URLs, queries or traversal segments.")



def validate_response_mapping(value: dict) -> None:
    fields = {"entity_id", "entity_version", "state"}
    if not isinstance(value, dict) or value.keys() - fields or any(
        not isinstance(field, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,127}", field)
        for field in value.values()
    ):
        raise ValidationError("Map supported observation fields to top-level JSON field names.")
