import pytest
from apps.policies.models import LifecyclePolicy
from apps.policies.services.llm_suggestions import (
    ExternalDataPermissionRequired,
    InvalidPolicyDraft,
    suggest_policy_draft,
)
from django.test import override_settings

OPENAPI = {
    "openapi": "3.0.3",
    "paths": {"/profiles": {"delete": {"summary": "Delete a profile"}}},
    "components": {"securitySchemes": {"api_key": {"value": "must-not-leave"}}},
}
VALID_DRAFT = {
    "schema_version": "1.0",
    "domain": "USER_PROFILE",
    "components": ["primary", "search"],
    "rules": [{"code": "DELETE_PROPAGATION", "enabled": True, "deadline_ms": 500}],
}


def test_llm_feature_off_is_an_offline_noop():
    called = False

    def provider(request):
        nonlocal called
        called = True
        return VALID_DRAFT

    assert suggest_policy_draft(OPENAPI, ("Deletion must propagate.",), provider) is None
    assert not called


@override_settings(LLM_POLICY_SUGGESTIONS_ENABLED=True)
def test_provider_never_receives_data_without_explicit_permission():
    with pytest.raises(ExternalDataPermissionRequired):
        suggest_policy_draft(OPENAPI, ("Deletion must propagate.",), lambda request: VALID_DRAFT)


@override_settings(LLM_POLICY_SUGGESTIONS_ENABLED=True)
def test_valid_draft_is_sanitized_validated_and_remains_inert():
    received = []

    def provider(request):
        received.append(request)
        return VALID_DRAFT

    suggestion = suggest_policy_draft(
        OPENAPI, ("Deletion must propagate.",), provider, allow_external_data=True,
    )

    assert suggestion.definition == VALID_DRAFT and suggestion.requires_explicit_approval
    assert len(suggestion.input_digest) == 64
    assert received[0].business_rules == ("Deletion must propagate.",)
    assert received[0].openapi_document["components"]["securitySchemes"]["api_key"] == "[REDACTED]"


@pytest.mark.django_db
@override_settings(LLM_POLICY_SUGGESTIONS_ENABLED=True)
def test_suggestion_does_not_create_or_activate_a_policy_revision(django_user_model):
    policy = LifecyclePolicy.objects.create(name="No auto activation", created_by=django_user_model.objects.create_user("draft-owner"))

    suggestion = suggest_policy_draft(
        OPENAPI, ("Deletion must propagate.",), lambda request: VALID_DRAFT, allow_external_data=True,
    )

    policy.refresh_from_db()
    assert suggestion is not None and policy.active_revision is None and not policy.revisions.exists()


@override_settings(LLM_POLICY_SUGGESTIONS_ENABLED=True)
def test_invalid_provider_draft_is_rejected_before_any_policy_revision_can_exist():
    with pytest.raises(InvalidPolicyDraft):
        suggest_policy_draft(OPENAPI, ("Deletion must propagate.",), lambda request: {"rules": []}, allow_external_data=True)
