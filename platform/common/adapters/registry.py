from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..errors import DataJourneyError, ErrorCode
from ..http import LocalHTTPClient
from .base import TargetAdapter


@dataclass(frozen=True)
class AdapterConfig:
    base_url: str
    endpoint_paths: Mapping[str, str]
    response_mapping: Mapping[str, str]
    auth_env_key: str = ""


AdapterFactory = Callable[[AdapterConfig, LocalHTTPClient], TargetAdapter]


class AdapterRegistry:
    def __init__(self, factories: Mapping[str, AdapterFactory]):
        self._factories = dict(factories)

    def build(self, key: str, config: AdapterConfig, client: LocalHTTPClient) -> TargetAdapter:
        factory = self._factories.get(key)
        if factory is None:
            raise DataJourneyError(ErrorCode.UNSUPPORTED_CAPABILITY, "Target adapter is not available.")
        return factory(config, client)
