import logging
import math
from collections.abc import Mapping
from contextlib import contextmanager
from http.cookiejar import CookieJar, DefaultCookiePolicy

import httpx

from ..clocks import monotonic_now_ns, remaining_seconds
from ..errors import DataJourneyError, ErrorCode
from ..security.redaction import private_http_exchange
from ..security.targets import configured_ports, local_target

logger = logging.getLogger(__name__)


class LocalHTTPClient:
    def __init__(
        self, *, timeout: float = 5.0, transport: httpx.BaseTransport | None = None, deadline: int | None = None,
    ):
        if not math.isfinite(timeout) or not 0 < timeout <= 30:
            raise ValueError("HTTP timeout must be between 0 and 30 seconds")
        self._ports = configured_ports()
        self._timeout = timeout
        self._deadline = deadline
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout),
            follow_redirects=False,
            trust_env=False,
            cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=())),
            transport=transport,
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()

    def close(self):
        self._client.close()

    @contextmanager
    def limit_deadline(self, deadline: int):
        previous = self._deadline
        self._deadline = deadline if previous is None else min(previous, deadline)
        try:
            yield
        finally:
            self._deadline = previous

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        json: object = None,
    ) -> httpx.Response:
        target = local_target(url, self._ports)
        if headers and any(name.lower() == "host" for name in headers):
            raise DataJourneyError(ErrorCode.TARGET_NOT_ALLOWED, "Custom Host headers are not allowed.")
        timeout = self._timeout
        if self._deadline is not None:
            timeout = min(timeout, remaining_seconds(self._deadline, monotonic_now_ns()))
            if not timeout:
                raise DataJourneyError(ErrorCode.TIMEOUT, "Local HTTP deadline expired before the request.")
        try:
            with private_http_exchange():
                response = self._client.request(method, target, headers=headers, json=json, timeout=timeout)
        except httpx.TimeoutException:
            raise DataJourneyError(ErrorCode.TIMEOUT, "Local HTTP request timed out.") from None
        except (httpx.ProtocolError, httpx.DecodingError, httpx.InvalidURL):
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Invalid local HTTP exchange.") from None
        except httpx.TransportError:
            raise DataJourneyError(ErrorCode.CONNECTION_ERROR, "Local HTTP connection failed.") from None

        if 300 <= response.status_code < 400 and "location" in response.headers:
            raise DataJourneyError(ErrorCode.INVALID_RESPONSE, "Local HTTP redirects are disabled.")
        logger.debug("Local HTTP response status=%d", response.status_code)
        return response
