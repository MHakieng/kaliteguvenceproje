from django.conf import settings
from django.urls import include, path
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    renderer_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@renderer_classes([JSONRenderer])
def health(request):
    return Response({"status": "ok", "service": "sut_reference"})


urlpatterns = [
    path("health/", health, name="health"),
    path("api/v1/", include("apps.accounts.urls")),
]

if settings.LOCAL_TEST_MODE:
    urlpatterns.append(path("test-control/v1/", include("apps.testcontrol.urls")))
