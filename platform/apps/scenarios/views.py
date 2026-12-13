from common.adapters.mapped import normalize_capabilities
from common.errors import DataJourneyError
from django.core.exceptions import ValidationError as DomainValidationError
from rest_framework import generics, serializers
from rest_framework.exceptions import APIException, ErrorDetail, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from apps.targets.models import TestTarget

from .models import TestScenario
from .serializers import ScenarioDetailSerializer, ScenarioSerializer
from .services.planning import plan_scenario


class ScenarioCapabilityError(APIException):
    status_code = 422


class ScenarioCapabilitiesUnavailable(APIException):
    status_code = 503
    default_detail = "A successful target connection check is required."
    default_code = "target_capabilities_unavailable"


class ScenarioListView(generics.ListAPIView):
    serializer_class = ScenarioSerializer
    queryset = TestScenario.objects.filter(active_revision__isnull=False).select_related("active_revision").order_by("code")


class ScenarioDetailView(generics.RetrieveAPIView):
    serializer_class = ScenarioDetailSerializer
    queryset = ScenarioListView.queryset

    def retrieve(self, request, *args, **kwargs):
        scenario = self.get_object()
        target_id = request.query_params.get("target_id")
        variant = request.query_params.get("variant")
        if target_id is None:
            if variant is not None:
                raise ValidationError({"target_id": "Required when selecting a variant."})
            return Response(self.get_serializer(scenario).data)

        try:
            target_id = serializers.UUIDField().run_validation(target_id)
        except ValidationError as exc:
            raise ValidationError({"target_id": exc.detail}) from None
        target = get_object_or_404(TestTarget, pk=target_id, owner=request.user)
        snapshot = None
        if target.enabled and target.last_health_status == TestTarget.Health.HEALTHY and target.last_health_at:
            snapshot = target.capability_snapshots.filter(
                captured_at__gte=target.last_health_at, is_valid=True,
            ).order_by("-captured_at", "-id").first()
        if snapshot is None or not isinstance(snapshot.capabilities_json, dict):
            raise ScenarioCapabilitiesUnavailable()
        try:
            capabilities = normalize_capabilities(snapshot.capabilities_json)
        except DataJourneyError:
            raise ScenarioCapabilitiesUnavailable() from None
        try:
            plan = plan_scenario(
                scenario.active_revision.definition_json, required_mode=scenario.required_mode,
                target_mode=target.mode, capabilities=capabilities, variant=variant,
            )
        except DomainValidationError as exc:
            raise ValidationError(exc.messages) from None
        if plan.reason_code:
            raise ScenarioCapabilityError({
                "detail": ErrorDetail("Target does not support this scenario.", code=plan.reason_code),
                "missing_capabilities": [capability.value for capability in plan.missing_capabilities],
                "required_mode": plan.required_mode,
            })
        return Response(self.get_serializer(scenario).data)
