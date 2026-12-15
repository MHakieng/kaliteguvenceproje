from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from django.views.generic import TemplateView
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
    return Response({"status": "ok", "service": "platform"})


urlpatterns = [
    path("", login_required(TemplateView.as_view(template_name="dashboard/index.html")), name="dashboard"),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("health/", health, name="health"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.targets.urls")),
    path("api/v1/", include("apps.policies.urls")),
    path("api/v1/", include("apps.scenarios.urls")),
    path("api/v1/", include("apps.executions.urls")),
    path("api/v1/", include("apps.evidence.urls")),
]
