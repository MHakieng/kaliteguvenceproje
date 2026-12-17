from typing import ClassVar

from django import forms
from django.db import transaction

from apps.policies.forms import PolicyDefinitionForm
from apps.policies.models import LifecyclePolicy, PolicyRevision
from apps.scenarios.models import TestScenario
from apps.targets.models import TestTarget


class TargetForm(forms.ModelForm):
    class Meta:
        model = TestTarget
        fields = (
            "name", "kind", "mode", "base_url", "environment_label", "adapter_key",
            "endpoint_paths", "response_mapping", "auth_env_key", "enabled",
        )
        widgets: ClassVar[dict] = {
            "endpoint_paths": forms.Textarea(attrs={"rows": 3}),
            "response_mapping": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts: ClassVar[dict] = {
            "auth_env_key": "Yalnız çevre değişkeni adı girin; gizli değeri yazmayın.",
            "endpoint_paths": "Geçerli JSON nesnesi (isteğe bağlı).",
            "response_mapping": "Geçerli JSON nesnesi (isteğe bağlı).",
        }
        labels: ClassVar[dict] = {
            "name": "Hedef adı",
            "kind": "Hedef türü",
            "mode": "Çalışma modu",
            "base_url": "Temel adres",
            "environment_label": "Ortam etiketi",
            "adapter_key": "Adaptör anahtarı",
            "endpoint_paths": "Uç nokta yolları",
            "response_mapping": "Yanıt eşlemesi",
            "auth_env_key": "Kimlik bilgisi çevre değişkeni",
            "enabled": "Etkin",
        }

    def clean(self):
        cleaned = super().clean()
        kind, mode = cleaned.get("kind"), cleaned.get("mode")
        expected = {
            TestTarget.Kind.REFERENCE: TestTarget.Mode.INSTRUMENTED,
            TestTarget.Kind.SECONDARY: TestTarget.Mode.BLACK_BOX,
        }.get(kind)
        if expected and mode != expected:
            self.add_error("mode", f"{kind} hedefi için {expected} modu gerekir.")
        return cleaned

    def clean_endpoint_paths(self):
        return self.cleaned_data["endpoint_paths"] or {}

    def clean_response_mapping(self):
        return self.cleaned_data["response_mapping"] or {}


class PolicyCreateForm(PolicyDefinitionForm):
    name = forms.CharField(max_length=150, label="Politika adı")
    description = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}), label="Açıklama")

    def save(self, user):
        if not self.is_valid():
            raise ValueError("Cannot save an invalid policy form.")
        with transaction.atomic():
            policy = LifecyclePolicy.objects.create(
                name=self.cleaned_data["name"],
                description=self.cleaned_data["description"],
                created_by=user,
            )
            super().save(policy)
        return policy


class TargetChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, target):
        return target.name


class PolicyRevisionChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, revision):
        return f"{revision.policy.name} — Revizyon {revision.version}"


class ScenarioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, scenario):
        return f"{scenario.code} — {scenario.name}"


class RunStartForm(forms.Form):
    target = TargetChoiceField(queryset=TestTarget.objects.none(), label="Hedef")
    policy_revision = PolicyRevisionChoiceField(queryset=PolicyRevision.objects.none(), label="Politika revizyonu")
    scenario = ScenarioChoiceField(queryset=TestScenario.objects.none(), label="Senaryo")
    variant = forms.CharField(max_length=64, required=False, label="Varyant")
    seed = forms.IntegerField(required=False, label="Seed")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["target"].queryset = TestTarget.objects.filter(owner=user, enabled=True).order_by("name", "id")
        self.fields["policy_revision"].queryset = PolicyRevision.objects.filter(
            policy__created_by=user, frozen=True,
        ).select_related("policy").order_by("policy__name", "-version")
        self.fields["scenario"].queryset = TestScenario.objects.filter(
            active_revision__isnull=False,
        ).order_by("code")
