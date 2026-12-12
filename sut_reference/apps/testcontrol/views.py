from django.db import DatabaseError
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.outbox.models import EventDelivery

from .permissions import LocalTestPermission
from .services.deliveries import set_delivery_hold
from .services.observation import event_trace, observe_entity
from .services.reset import reset_run


class RunScopeSerializer(serializers.Serializer):
    run_id = serializers.UUIDField()


class TestControlView(APIView):
    authentication_classes = ()
    permission_classes = (LocalTestPermission,)
    parser_classes = (JSONParser,)
    renderer_classes = (JSONRenderer,)


class CapabilitiesView(TestControlView):
    def get(self, request):
        return Response({"capabilities": [
            "CREATE", "READ", "UPDATE", "DELETE", "RESET", "COMPONENT_OBSERVATION", "EVENT_TRACE",
            "EVENT_HOLD", "EVENT_RELEASE",
        ]})


class ResetView(TestControlView):
    def post(self, request):
        scope = RunScopeSerializer(data=request.data)
        scope.is_valid(raise_exception=True)
        run_id = scope.validated_data["run_id"]
        try:
            removed = reset_run(run_id)
        except DatabaseError:
            return Response(
                {"code": "reset_incomplete", "run_id": run_id},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"run_id": run_id, "removed": removed})


class StateView(TestControlView):
    def get(self, request, entity_id):
        return Response({"entity_id": entity_id, "components": observe_entity(entity_id)})


class EventsView(TestControlView):
    def get(self, request):
        scope = RunScopeSerializer(data=request.query_params)
        scope.is_valid(raise_exception=True)
        run_id = scope.validated_data["run_id"]
        return Response({"run_id": run_id, "events": event_trace(run_id, request.query_params.get("correlation_id"))})


class DeliveryTransitionView(TestControlView):
    hold = False

    def post(self, request, delivery_id):
        scope = RunScopeSerializer(data=request.data)
        scope.is_valid(raise_exception=True)
        run_id = scope.validated_data["run_id"]
        try:
            delivery, changed = set_delivery_hold(run_id, delivery_id, hold=self.hold)
        except EventDelivery.DoesNotExist:
            raise NotFound("Delivery not found for this run.") from None
        ack = {
            "action": "HOLD" if self.hold else "RELEASE",
            "run_id": run_id,
            "event_id": delivery.event_id,
            "delivery_id": delivery.pk,
            "correlation_id": delivery.event.correlation_id,
            "consumer": delivery.consumer,
            "state": delivery.state,
        }
        if not changed:
            return Response({"code": "invalid_delivery_state", **ack}, status=status.HTTP_409_CONFLICT)
        return Response(ack)
