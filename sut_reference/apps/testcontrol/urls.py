from django.urls import path

from .views import CapabilitiesView, EventsView, ResetView, StateView

urlpatterns = [
    path("capabilities/", CapabilitiesView.as_view(), name="test-control-capabilities"),
    path("reset/", ResetView.as_view(), name="test-control-reset"),
    path("state/<uuid:entity_id>/", StateView.as_view(), name="test-control-state"),
    path("events/", EventsView.as_view(), name="test-control-events"),
]
