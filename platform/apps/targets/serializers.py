from collections.abc import Mapping

from django.core.exceptions import ValidationError
from rest_framework import serializers

from .models import TestTarget
from .validators import canonical_base_url

_CONNECTION_FIELDS = frozenset({"kind", "mode", "base_url", "environment_label", "adapter_key", "endpoint_paths", "response_mapping", "auth_env_key"})


class TestTargetSerializer(serializers.ModelSerializer):
    # Apply the G005 policy to the untrimmed URL and store its pinned origin.
    base_url = serializers.CharField(max_length=255, trim_whitespace=False)

    class Meta:
        model = TestTarget
        fields = (
            "id", "name", "kind", "mode", "base_url", "environment_label", "adapter_key",
            "endpoint_paths", "response_mapping", "auth_env_key", "enabled", "owner", "created_at", "updated_at",
            "last_health_status", "last_health_at",
        )
        read_only_fields = ("id", "owner", "created_at", "updated_at", "last_health_status", "last_health_at")

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            forbidden = data.keys() - writable
            if forbidden:
                raise serializers.ValidationError({name: "Unknown or read-only field." for name in forbidden})
        return super().to_internal_value(data)

    def validate_base_url(self, value):
        try:
            return canonical_base_url(value)
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages, code=exc.code) from None

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        mode = attrs.get("mode", getattr(self.instance, "mode", None))
        expected = (
            TestTarget.Mode.INSTRUMENTED if kind == TestTarget.Kind.REFERENCE else TestTarget.Mode.BLACK_BOX
        )
        if mode != expected:
            raise serializers.ValidationError({"mode": f"{kind} targets require {expected} mode."})
        return attrs

    def update(self, instance, validated_data):
        if any(getattr(instance, key) != validated_data[key] for key in _CONNECTION_FIELDS & validated_data.keys()):
            validated_data.update(last_health_status=TestTarget.Health.UNCHECKED, last_health_at=None)
        return super().update(instance, validated_data)
