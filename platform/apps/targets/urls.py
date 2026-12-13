from django.urls import path

from .views import TargetDetailView, TargetListCreateView

urlpatterns = [
    path("targets/", TargetListCreateView.as_view(), name="target-list-create"),
    path("targets/<uuid:pk>/", TargetDetailView.as_view(), name="target-detail"),
]
