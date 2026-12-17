from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import FormView, RedirectView, TemplateView
from rest_framework.exceptions import APIException

from apps.evidence.services.export import ReportNotReady, create_report_snapshot
from apps.evidence.services.replay import ReplayNotReady, queue_replay
from apps.evidence.services.timeline import build_timeline
from apps.executions.models import ExecutionState, TestRun
from apps.executions.services.recovery import request_cancel
from apps.executions.services.run_service import queue_run
from apps.scenarios.models import TestScenario
from apps.scenarios.services.planning import plan_scenario
from apps.targets.connection import check_target, current_target_capabilities
from apps.targets.models import TestTarget

from .forms import PolicyCreateForm, RunStartForm, TargetForm


class HomeRedirectView(LoginRequiredMixin, RedirectView):
    pattern_name = "target-list"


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


class RunListView(LoginRequiredMixin, FormView):
    template_name = "executions/list.html"
    form_class = RunStartForm
    success_url = "/runs/"

    def get_form_kwargs(self):
        return super().get_form_kwargs() | {"user": self.request.user}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        runs = TestRun.objects.filter(requested_by=self.request.user).select_related(
            "target", "scenario_revision__scenario", "policy_revision__policy",
        )
        selected_state = self.request.GET.get("state", "")
        selected_outcome = self.request.GET.get("outcome", "")
        errors = []
        if selected_state:
            if selected_state in ExecutionState.values:
                runs = runs.filter(execution_state=selected_state)
            else:
                errors.append("Geçersiz yürütme filtresi yok sayıldı.")
                selected_state = ""
        outcome_values = tuple(value for value, _ in TestRun._meta.get_field("test_outcome").choices)
        if selected_outcome:
            if selected_outcome in outcome_values:
                runs = runs.filter(test_outcome=selected_outcome)
            else:
                errors.append("Geçersiz ürün sonucu filtresi yok sayıldı.")
                selected_outcome = ""
        counts = {row["execution_state"]: row["count"] for row in runs.values("execution_state").annotate(count=Count("pk"))}
        summary = tuple({"label": label, "count": counts.get(value, 0)} for value, label in ExecutionState.choices)
        context.update({
            "runs": runs.order_by("-created_at"),
            "selected_state": selected_state,
            "selected_outcome": selected_outcome,
            "state_choices": ExecutionState.choices,
            "outcome_choices": TestRun._meta.get_field("test_outcome").choices,
            "run_summary": summary,
            "run_total": sum(counts.values()),
            "filter_error": " ".join(errors),
        })
        return context

    def form_valid(self, form):
        try:
            run = queue_run(
                requested_by=self.request.user,
                target_id=form.cleaned_data["target"].pk,
                policy_revision_id=form.cleaned_data["policy_revision"].pk,
                scenario_code=form.cleaned_data["scenario"].code,
                variant=form.cleaned_data["variant"] or None,
                seed=form.cleaned_data["seed"],
            )
        except APIException as exc:
            detail = exc.detail
            if isinstance(detail, dict):
                detail = " ".join(str(message) for messages in detail.values() for message in messages)
            form.add_error(None, str(detail))
            return self.form_invalid(form)
        messages.success(self.request, "Koşu kuyruğa alındı; durum ekranından izleyin.")
        return HttpResponseRedirect(reverse("run-detail", kwargs={"pk": run.pk}))


class RunDetailView(LoginRequiredMixin, TemplateView):
    template_name = "executions/detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        run = get_object_or_404(
            TestRun.objects.filter(requested_by=self.request.user).select_related(
                "target", "scenario_revision__scenario", "policy_revision__policy",
            ).prefetch_related("steps", "rule_evaluations__violations"),
            pk=self.kwargs["pk"],
        )
        context["run"] = run
        context["can_cancel"] = run.execution_state not in {
            ExecutionState.COMPLETED, ExecutionState.ERROR, ExecutionState.CANCELLED,
        }
        return context


class RunCancelPageView(LoginRequiredMixin, TemplateView):
    def post(self, request, pk):
        try:
            request_cancel(pk, request.user)
            messages.success(request, "İptal isteği kaydedildi.")
        except APIException as exc:
            messages.error(request, str(exc.detail))
        return redirect("run-detail", pk=pk)


class RunTimelinePageView(LoginRequiredMixin, TemplateView):
    template_name = "evidence/timeline.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        run = get_object_or_404(TestRun, pk=self.kwargs["pk"], requested_by=self.request.user)
        timeline = build_timeline(run)
        context.update({
            "run": run,
            "timeline": timeline,
            "kinds": sorted({entry["kind"] for entry in timeline["entries"]}),
        })
        return context


class RunReportPageView(LoginRequiredMixin, TemplateView):
    template_name = "evidence/report_page.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        run = get_object_or_404(TestRun, pk=self.kwargs["pk"], requested_by=self.request.user)
        try:
            snapshot = create_report_snapshot(run.pk)
        except ReportNotReady:
            context["report_error"] = "Rapor yalnız terminal durumdaki koşular için hazırdır."
        else:
            context["report"] = snapshot.summary_json
        context["run"] = run
        return context


class RunReplayPageView(LoginRequiredMixin, TemplateView):
    def post(self, request, pk):
        source = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        try:
            replay = queue_replay(source.pk, request.user).new_run
        except ReplayNotReady as exc:
            messages.error(request, str(exc))
            return redirect("report-page", pk=source.pk)
        messages.success(request, "Replay için yeni koşu kuyruğa alındı.")
        return redirect("run-detail", pk=replay.pk)
