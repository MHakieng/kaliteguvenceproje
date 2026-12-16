from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.generic import FormView, TemplateView

from apps.scenarios.models import TestScenario
from apps.scenarios.services.planning import plan_scenario
from apps.targets.connection import check_target, current_target_capabilities
from apps.targets.models import TestTarget

from .forms import PolicyCreateForm, TargetForm


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"


class TargetListView(LoginRequiredMixin, FormView):
    template_name = "targets/list.html"
    form_class = TargetForm
    success_url = "/targets/"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["targets"] = TestTarget.objects.filter(owner=self.request.user).order_by("name", "id")
        return context

    def form_valid(self, form):
        target = form.save(commit=False)
        target.owner = self.request.user
        target.save()
        messages.success(self.request, "Hedef eklendi. Çalıştırmadan önce bağlantıyı kontrol edin.")
        return super().form_valid(form)


class TargetCheckView(LoginRequiredMixin, TemplateView):
    def post(self, request, pk):
        target = get_object_or_404(TestTarget, pk=pk, owner=request.user)
        result = check_target(target)
        if result is None:
            messages.error(request, "Hedef yapılandırması kontrol sırasında değişti; tekrar deneyin.")
        elif result["error_code"]:
            messages.error(request, f"Bağlantı başarısız: {result['error_code']}")
        else:
            messages.success(request, f"Bağlantı sağlıklı. Yetenekler: {', '.join(result['capabilities']) or 'yok'}.")
        return HttpResponseRedirect(reverse("target-list"))


class PolicyListView(LoginRequiredMixin, FormView):
    template_name = "policies/list.html"
    form_class = PolicyCreateForm
    success_url = "/policies/"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["policies"] = self.request.user.lifecyclepolicy_set.select_related("active_revision").order_by("name", "id")
        return context

    def form_valid(self, form):
        form.save(self.request.user)
        messages.success(self.request, "Politika ve dondurulmuş ilk revizyon oluşturuldu.")
        return super().form_valid(form)


class ScenarioListView(LoginRequiredMixin, TemplateView):
    template_name = "scenarios/list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        targets = TestTarget.objects.filter(owner=self.request.user, enabled=True).order_by("name", "id")
        selected_id = self.request.GET.get("target")
        target = targets.filter(pk=selected_id).first() if selected_id else None
        capabilities = current_target_capabilities(target) if target else None
        scenarios = TestScenario.objects.filter(active_revision__isnull=False).select_related("active_revision").order_by("code")
        context.update({
            "targets": targets,
            "selected_target": target,
            "scenario_rows": [
                (scenario, plan_scenario(
                    scenario.active_revision.definition_json,
                    required_mode=scenario.required_mode,
                    target_mode=target.mode if target else scenario.required_mode,
                    capabilities=capabilities,
                ))
                for scenario in scenarios
            ],
        })
        return context
