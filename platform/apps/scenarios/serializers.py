from rest_framework import serializers

from .models import ScenarioRevision, TestScenario
from .services.capabilities import required_capabilities


class ScenarioRevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScenarioRevision
        fields = ("id", "version", "definition_json", "sha256", "frozen", "created_at")


class ScenarioSerializer(serializers.ModelSerializer):
    requires = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()

    class Meta:
        model = TestScenario
        fields = ("id", "code", "name", "description", "priority", "required_mode", "active_revision", "requires", "variants")

    def get_requires(self, scenario):
        return sorted(required_capabilities(scenario.active_revision.definition_json, scenario.required_mode))

    def get_variants(self, scenario):
        return sorted(scenario.active_revision.definition_json.get("variants", {}))


class ScenarioDetailSerializer(ScenarioSerializer):
    active_revision = ScenarioRevisionSerializer(read_only=True)
