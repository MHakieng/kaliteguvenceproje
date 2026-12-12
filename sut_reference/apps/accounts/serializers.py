from collections.abc import Mapping

from rest_framework import serializers

from .models import ProfileRecord


class ProfileInputSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=150)
    email_fake = serializers.EmailField(max_length=254)

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            invalid = data.keys() - self.fields.keys()
            if invalid:
                raise serializers.ValidationError({name: "Unknown or read-only field." for name in invalid})
            if not data:
                raise serializers.ValidationError({"non_field_errors": ["Provide at least one profile field."]})
            invalid_types = {key: "A text value is required." for key, value in data.items() if not isinstance(value, str)}
            if invalid_types:
                raise serializers.ValidationError(invalid_types)
        return super().to_internal_value(data)

    def validate_email_fake(self, value):
        domain = value.rsplit("@", 1)[-1].lower()
        if not domain.endswith(".test") and domain not in {"example.com", "example.net", "example.org"}:
            raise serializers.ValidationError("Use a reserved synthetic email domain.")
        return value


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileRecord
        fields = (
            "id", "display_name", "email_fake", "entity_version", "lifecycle_state",
            "created_at", "updated_at", "deleted_at",
        )
