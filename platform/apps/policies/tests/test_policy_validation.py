import pytest
from apps.policies.forms import PolicyDefinitionForm
from apps.policies.models import LifecyclePolicy
from apps.policies.serializers import PolicyRevisionSerializer
from apps.policies.services.snapshot import create_revision
from django.core.exceptions import ValidationError

BASE = {"schema_version": "1.0", "domain": "USER_PROFILE", "components": ["primary", "cache", "search"]}


@pytest.fixture
def policy(django_user_model):
    user = django_user_model.objects.create_user(username="author")
    return LifecyclePolicy.objects.create(name="Profile lifecycle", created_by=user)


@pytest.mark.django_db
def test_serializer_and_form_create_new_frozen_revisions(policy):
    rules = [
        {"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 850, "scope": ["cache"]},
        {"code": "NO_RESURRECTION", "enabled": True, "observation_window_ms": 1300},
        {"code": "NO_STALE_OVERWRITE", "enabled": True},
        {"code": "CONVERGENCE_DEADLINE", "enabled": True, "deadline_ms": 1600},
        {
            "code": "RECOVERY_CONSISTENCY", "enabled": True,
            "params": {"deadline_ms": 2400}, "required_capabilities": ["RESTORE"],
        },
    ]
    definition = BASE | {"rules": rules}
    serializer = PolicyRevisionSerializer(data={"definition_json": definition})
    assert serializer.is_valid(), serializer.errors
    first = serializer.save(policy=policy)
    form = PolicyDefinitionForm({
        "components": ["primary", "cache"], "DELETE_PROPAGATION": "on", "DELETE_PROPAGATION_deadline_ms": "1100",
    })
    assert form.is_valid(), form.errors
    second = form.save(policy)
    policy.refresh_from_db()
    first.refresh_from_db()
    assert first.definition_json == definition
    assert policy.active_revision_id == second.id and second.version == 2
    assert second.definition_json["rules"][0]["deadline_ms"] == 1100


@pytest.mark.parametrize("rule", [
    {"code": "UNKNOWN", "enabled": True},
    {"code": "DELETE_PROPAGATION", "enabled": True},
    {"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": -1},
    {"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": True},
    {"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": "3000"},
    {"code": "NO_RESURRECTION", "enabled": True, "observation_window_ms": 1.5},
    {"code": "NO_STALE_OVERWRITE", "enabled": "true"},
    {"code": "NO_STALE_OVERWRITE", "enabled": True, "scope": "primary"},
    {"code": "NO_STALE_OVERWRITE", "enabled": True, "scope": ["external"]},
    {"code": "NO_STALE_OVERWRITE", "enabled": True, "required_capabilities": ["MADE_UP"]},
    {"code": "NO_STALE_OVERWRITE", "enabled": True, "params": {"expression": "print('example')"}},
])
def test_serializer_rejects_bad_rule_definitions(rule):
    serializer = PolicyRevisionSerializer(data={"definition_json": BASE | {"rules": [rule]}})
    assert not serializer.is_valid()
    assert "definition_json" in serializer.errors


@pytest.mark.django_db
def test_bad_form_and_direct_service_input_cannot_create_revision(policy):
    form = PolicyDefinitionForm({
        "components": ["primary"], "DELETE_PROPAGATION": "on", "DELETE_PROPAGATION_deadline_ms": "-1",
    })
    assert not form.is_valid()
    assert "non-negative integer" in form.non_field_errors()[0]
    with pytest.raises(ValueError, match="invalid policy form"):
        form.save(policy)
    with pytest.raises(ValidationError, match="scope"):
        create_revision(policy.pk, BASE | {
            "components": ["primary"],
            "rules": [{"code": "NO_STALE_OVERWRITE", "enabled": True, "scope": ["cache"]}],
        })
    policy.refresh_from_db()
    assert policy.active_revision_id is None and not policy.revisions.exists()
