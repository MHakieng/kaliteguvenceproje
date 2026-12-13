from django.db import transaction
from rest_framework import serializers

from .models import LifecyclePolicy, PolicyRevision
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

class LifecyclePolicySerializer(serializers.ModelSerializer):
    definition_json = serializers.JSONField(
        validators=[validate_policy_definition], write_only=True, required=False
    )
    active_revision = PolicyRevisionSerializer(read_only=True)

    class Meta:
        model = LifecyclePolicy
        fields = ("id", "name", "domain", "description", "definition_json", "active_revision")
        read_only_fields = ("id",)

    @transaction.atomic
    def create(self, validated_data):
        definition = validated_data.pop("definition_json", None)
        policy = super().create(validated_data)
        if definition is not None:
            policy.active_revision = create_revision(policy.pk, definition)
        return policy
