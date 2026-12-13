from django.urls import path

from .views import TargetCheckView, TargetDetailView, TargetListCreateView

urlpatterns = [
    path("targets/", TargetListCreateView.as_view(), name="target-list-create"),
    path("targets/<str:pk>/check/", TargetCheckView.as_view(), name="target-check"),
    path("targets/<str:pk>/", TargetDetailView.as_view(), name="target-detail"),
]
