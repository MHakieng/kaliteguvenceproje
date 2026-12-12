from django.urls import path

from .views import (
    CapabilitiesView,
    DeliveryTransitionView,
    EventsView,
    ResetView,
    StateView,
)

urlpatterns = [
    path("capabilities/", CapabilitiesView.as_view(), name="test-control-capabilities"),
    path("reset/", ResetView.as_view(), name="test-control-reset"),
    path("state/<uuid:entity_id>/", StateView.as_view(), name="test-control-state"),
    path("events/", EventsView.as_view(), name="test-control-events"),
    path("deliveries/<uuid:delivery_id>/hold/", DeliveryTransitionView.as_view(hold=True), name="test-control-hold"),
    path("deliveries/<uuid:delivery_id>/release/", DeliveryTransitionView.as_view(), name="test-control-release"),
]
