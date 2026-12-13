from django import forms

from .services.snapshot import create_revision
from .services.validation import COMPONENTS, RULE_TIMING, validate_policy_definition


class PolicyDefinitionForm(forms.Form):
    components = forms.MultipleChoiceField(
        choices=[(component, component) for component in COMPONENTS],
        widget=forms.CheckboxSelectMultiple,
        label="Bilesenler",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for code, timing in RULE_TIMING.items():
            self.fields[code] = forms.BooleanField(label=code, required=False)
            if timing:
                self.fields[f"{code}_{timing}"] = forms.IntegerField(label=f"{code} / {timing}", required=False)

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        rules = []
        for code, timing in RULE_TIMING.items():
            if cleaned[code]:
                rule = {"code": code, "enabled": True}
                if timing and (duration := cleaned[f"{code}_{timing}"]) is not None:
                    rule[timing] = duration
                rules.append(rule)
        definition = {"schema_version": "1.0", "domain": "USER_PROFILE", "components": cleaned["components"], "rules": rules}
        validate_policy_definition(definition)
        cleaned["definition_json"] = definition
        return cleaned

    def save(self, policy):
        if not self.is_valid():
            raise ValueError("Cannot save an invalid policy form.")
        return create_revision(policy.pk, self.cleaned_data["definition_json"])
