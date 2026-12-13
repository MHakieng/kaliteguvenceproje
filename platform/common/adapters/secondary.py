from dataclasses import replace

from ..http import LocalHTTPClient
from .mapped import MappedHTTPAdapter
from .registry import AdapterConfig

_DETAIL = "/v2/members/{member_id}/"
_ENDPOINTS = {
    "create": "/v2/members/",
    "read": _DETAIL + "status/",
    "update": _DETAIL,
    "delete": _DETAIL,
}
_RESPONSE = {"entity_id": "memberId", "state": "accountStatus"}


def build_secondary_adapter(config: AdapterConfig, client: LocalHTTPClient) -> MappedHTTPAdapter:
    mapping = {key: config.response_mapping.get(key, field) for key, field in _RESPONSE.items()}
    config = replace(config, endpoint_paths=_ENDPOINTS | dict(config.endpoint_paths), response_mapping=mapping)
    return MappedHTTPAdapter(config, client, request_mapping={"display_name": "fullName"})
