from hmac import compare_digest

from django.conf import settings
from rest_framework.permissions import BasePermission


class LocalTestPermission(BasePermission):
    message = "Test control requires an authorized local test request."

    def has_permission(self, request, view):
        if not settings.LOCAL_TEST_MODE or request.META.get("REMOTE_ADDR") != "127.0.0.1":
            return False

        port = str(settings.SUT_REFERENCE_PORT)
        host = request.headers.get("Host", "").lower()
        allowed_hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if port == "80":
            allowed_hosts.update(("localhost", "127.0.0.1"))
        if request.META.get("SERVER_PORT") != port or host not in allowed_hosts:
            return False

        expected = settings.SUT_REFERENCE_TEST_TOKEN
        supplied = request.headers.get("X-Test-Token", "")
        return bool(expected.strip()) and compare_digest(expected.encode(), supplied.encode())
