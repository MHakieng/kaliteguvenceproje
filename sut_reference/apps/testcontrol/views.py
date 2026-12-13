from django.db import DatabaseError
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.outbox.models import EventDelivery
from apps.outbox.services.dispatcher import dispatch_delivery
from apps.outbox.services.variants import ConsumerVariant

from .permissions import LocalTestPermission
from .services.deliveries import set_delivery_hold
from .services.faults import drop_delivery, duplicate_delivery
from .services.observation import event_trace, observe_entity
from .services.recovery import set_temporary_failure
from .services.reset import reset_run


class RunScopeSerializer(serializers.Serializer):
    run_id = serializers.UUIDField()


class RecoverySerializer(RunScopeSerializer):
    delivery_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=("TEMPORARY_FAILURE", "RESTORE"))


class DispatchSerializer(RunScopeSerializer):
    delivery_ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=100)
    variant = serializers.ChoiceField(choices=tuple(ConsumerVariant), required=False)

    def validate(self, attrs):
        ids = attrs["delivery_ids"]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Each delivery ID must occur once.")
        if "variant" in attrs and len(ids) != 1:
            raise serializers.ValidationError("A faulty variant requires exactly one selected delivery.")
        return attrs


def delivery_ack(delivery):
    return {
        "run_id": delivery.event.run_id,
        "event_id": delivery.event_id,
        "delivery_id": delivery.pk,
        "correlation_id": delivery.event.correlation_id,
        "consumer": delivery.consumer,
        "state": delivery.state,
    }


class TestControlView(APIView):
    authentication_classes = ()
    permission_classes = (LocalTestPermission,)
    parser_classes = (JSONParser,)
    renderer_classes = (JSONRenderer,)


class CapabilitiesView(TestControlView):
    def get(self, request):
        return Response({
            "capabilities": [
                "CREATE", "READ", "UPDATE", "DELETE", "RESET", "COMPONENT_OBSERVATION", "EVENT_TRACE",
                "EVENT_HOLD", "EVENT_RELEASE", "EVENT_DROP", "EVENT_DUPLICATE", "EVENT_REORDER",
                "TEMPORARY_FAILURE", "RESTORE",
            ],
            "consumer_variants": list(ConsumerVariant),
        })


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
    action = "RELEASE"

    def post(self, request, delivery_id):
        scope = RunScopeSerializer(data=request.data)
        scope.is_valid(raise_exception=True)
        run_id = scope.validated_data["run_id"]
        try:
            if self.action == "DROP":
                delivery, changed = drop_delivery(run_id, delivery_id)
            elif self.action == "DUPLICATE":
                delivery, changed = duplicate_delivery(run_id, delivery_id), True
            else:
                delivery, changed = set_delivery_hold(run_id, delivery_id, hold=self.action == "HOLD")
        except EventDelivery.DoesNotExist:
            raise NotFound("Delivery not found for this run.") from None
        ack = {"action": self.action, **delivery_ack(delivery)}
        if self.action == "DUPLICATE":
            ack["source_delivery_id"] = delivery_id
        if not changed:
            return Response({"code": "invalid_delivery_state", **ack}, status=status.HTTP_409_CONFLICT)
        return Response(ack)


class DispatchView(TestControlView):
    def post(self, request):
        selection = DispatchSerializer(data=request.data)
        selection.is_valid(raise_exception=True)
        run_id = selection.validated_data["run_id"]
        ids = selection.validated_data["delivery_ids"]
        variant = selection.validated_data.get("variant")
        if EventDelivery.objects.filter(pk__in=ids, event__run_id=run_id).count() != len(ids):
            raise NotFound("Delivery not found for this run.")
        deliveries, skipped = [], []
        for delivery_id in ids:
            delivery = dispatch_delivery(delivery_id, run_id=run_id, variant=variant)
            if delivery is None:
                skipped.append(delivery_id)
            else:
                deliveries.append(delivery_ack(delivery))
        return Response({
            "run_id": run_id, "variant": variant or "healthy",
            "deliveries": deliveries, "skipped_delivery_ids": skipped,
        })


class RecoveryView(TestControlView):
    def post(self, request):
        selection = RecoverySerializer(data=request.data)
        selection.is_valid(raise_exception=True)
        fields = selection.validated_data
        action = fields["action"]
        try:
            delivery, changed = set_temporary_failure(
                fields["run_id"], fields["delivery_id"], restore=action == "RESTORE"
            )
        except EventDelivery.DoesNotExist:
            raise NotFound("Delivery not found for this run.") from None
        ack = {
            "action": action,
            "temporary_failure_armed": delivery.temporary_failure_armed,
            **delivery_ack(delivery),
        }
        if not changed:
            return Response({"code": "invalid_fault_state", **ack}, status=status.HTTP_409_CONFLICT)
        return Response({"acknowledged_at": timezone.now(), **ack})
