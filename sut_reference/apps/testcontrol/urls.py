from django.urls import path

from .views import (
    CapabilitiesView,
    DeliveryTransitionView,
    DispatchView,
    EventsView,
    RecoveryView,
    ResetView,
    StateView,
)

urlpatterns = [
    path("capabilities/", CapabilitiesView.as_view(), name="test-control-capabilities"),
    path("reset/", ResetView.as_view(), name="test-control-reset"),
    path("state/<uuid:entity_id>/", StateView.as_view(), name="test-control-state"),
    path("events/", EventsView.as_view(), name="test-control-events"),
    path("deliveries/<uuid:delivery_id>/hold/", DeliveryTransitionView.as_view(action="HOLD"), name="test-control-hold"),
    path("deliveries/<uuid:delivery_id>/release/", DeliveryTransitionView.as_view(), name="test-control-release"),
    path("deliveries/<uuid:delivery_id>/drop/", DeliveryTransitionView.as_view(action="DROP"), name="test-control-drop"),
    path(
        "deliveries/<uuid:delivery_id>/duplicate/",
        DeliveryTransitionView.as_view(action="DUPLICATE"),
        name="test-control-duplicate",
    ),
    path("dispatch/", DispatchView.as_view(), name="test-control-dispatch"),
    path("faults/", RecoveryView.as_view(), name="test-control-faults"),
]
