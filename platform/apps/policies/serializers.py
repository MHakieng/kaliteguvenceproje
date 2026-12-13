from rest_framework import serializers

from .models import PolicyRevision
from .services.snapshot import create_revision
from .services.validation import validate_policy_definition


class PolicyRevisionSerializer(serializers.ModelSerializer):
    definition_json = serializers.JSONField(validators=[validate_policy_definition])

    class Meta:
        model = PolicyRevision
        fields = ("id", "version", "definition_json", "definition_hash", "created_at", "frozen")
        read_only_fields = ("id", "version", "definition_hash", "created_at", "frozen")

    def create(self, validated_data):
        return create_revision(validated_data["policy"].pk, validated_data["definition_json"])

    def update(self, instance, validated_data):
        return create_revision(instance.policy_id, validated_data["definition_json"])
