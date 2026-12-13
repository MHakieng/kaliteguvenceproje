from django.urls import path

from .views import ScenarioDetailView, ScenarioListView

urlpatterns = [
    path("scenarios/", ScenarioListView.as_view(), name="scenario-list"),
    path("scenarios/<str:pk>/", ScenarioDetailView.as_view(), name="scenario-detail"),
]
