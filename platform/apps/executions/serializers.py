from collections.abc import Mapping

from rest_framework import serializers

from apps.scenarios.models import SCENARIO_CODES


class RunStartSerializer(serializers.Serializer):
    target_id = serializers.UUIDField()
    scenario_code = serializers.ChoiceField(choices=SCENARIO_CODES)
    policy_revision_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    variant = serializers.CharField(required=False, max_length=64, trim_whitespace=False)
    seed = serializers.IntegerField(required=False, min_value=-(2**63), max_value=2**63 - 1)

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and (unknown := data.keys() - self.fields.keys()):
            raise serializers.ValidationError({name: "Unknown field." for name in unknown})
        return super().to_internal_value(data)
