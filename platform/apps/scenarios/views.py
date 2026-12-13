from common.api_errors import ScenarioCapabilitiesUnavailable, ScenarioCapabilityError
from django.core.exceptions import ValidationError as DomainValidationError
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from apps.targets.connection import current_target_capabilities
from apps.targets.models import TestTarget

from .models import TestScenario
from .serializers import ScenarioDetailSerializer, ScenarioSerializer
from .services.planning import plan_scenario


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
        capabilities = current_target_capabilities(target)
        if capabilities is None:
            raise ScenarioCapabilitiesUnavailable()
        try:
            plan = plan_scenario(
                scenario.active_revision.definition_json, required_mode=scenario.required_mode,
                target_mode=target.mode, capabilities=capabilities, variant=variant,
            )
        except DomainValidationError as exc:
            raise ValidationError(exc.messages) from None
        if plan.reason_code:
            raise ScenarioCapabilityError(plan)
        return Response(self.get_serializer(scenario).data)
