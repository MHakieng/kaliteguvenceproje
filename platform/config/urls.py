from apps.dashboard.views import (
    HomeRedirectView,
    PolicyListView,
    RunCancelPageView,
    RunDetailView,
    RunListView,
    RunReplayPageView,
    RunReportPageView,
    RunTimelinePageView,
    ScenarioListView,
    TargetCheckView,
    TargetListView,
)
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from django.views.static import serve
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
    path("", HomeRedirectView.as_view(), name="home"),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("targets/", TargetListView.as_view(), name="target-list"),
    path("targets/<uuid:pk>/check/", TargetCheckView.as_view(), name="target-check-page"),
    path("policies/", PolicyListView.as_view(), name="policy-list"),
    path("scenarios/", ScenarioListView.as_view(), name="scenario-page"),
    path("runs/", RunListView.as_view(), name="run-list"),
    path("runs/<uuid:pk>/", RunDetailView.as_view(), name="run-detail"),
    path("runs/<uuid:pk>/cancel/", RunCancelPageView.as_view(), name="run-cancel-page"),
    path("runs/<uuid:pk>/timeline/", RunTimelinePageView.as_view(), name="timeline-page"),
    path("reports/<uuid:pk>/", RunReportPageView.as_view(), name="report-page"),
    path("runs/<uuid:pk>/replay/", RunReplayPageView.as_view(), name="run-replay-page"),
    path("health/", health, name="health"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.targets.urls")),
    path("api/v1/", include("apps.policies.urls")),
    path("api/v1/", include("apps.scenarios.urls")),
    path("api/v1/", include("apps.executions.urls")),
    path("api/v1/", include("apps.evidence.urls")),
]

# Local review uses DEBUG=False by default; serve only the committed static tree
# there without enabling Django's debug error pages.
if getattr(settings, "SERVE_LOCAL_STATIC_FILES", False):
    urlpatterns += [
        path("static/<path:path>", serve, {"document_root": settings.STATICFILES_DIRS[0]}),
    ]
