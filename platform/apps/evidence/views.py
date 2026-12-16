from django.http import HttpResponse
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.renderers import JSONRenderer, StaticHTMLRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.executions.models import TestRun

from .services.export import ReportNotReady, create_report_snapshot, render_report_html
from .services.replay import ReplayNotReady, queue_replay
from .services.timeline import build_timeline


class RunTimelineView(APIView):
    def get(self, request, pk):
        run = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        return Response(build_timeline(run))


class ReportNotReadyError(APIException):
    status_code = 409
    default_code = "report_not_ready"
    default_detail = "A report requires a terminal run."


class RunReportView(APIView):
    renderer_classes = (JSONRenderer, StaticHTMLRenderer)

    def get(self, request, pk):
        run = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        try:
            snapshot = create_report_snapshot(run.pk)
        except ReportNotReady as exc:
            raise ReportNotReadyError() from exc
        output = request.query_params.get("format", "json")
        if output == "html":
            return HttpResponse(render_report_html(snapshot), content_type="text/html; charset=utf-8")
        if output != "json":
            raise ValidationError({"format": "Expected json or html."})
        return Response(snapshot.summary_json)


class ReplayNotReadyError(APIException):
    status_code = 409
    default_code = "replay_not_ready"
    default_detail = "The source run is not ready for replay."


class RunReplayView(APIView):
    def post(self, request, pk):
        source = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        try:
            replay_request = queue_replay(source.pk, request.user)
        except ReplayNotReady as exc:
            raise ReplayNotReadyError(str(exc)) from exc
        replay = replay_request.new_run
        return Response({
            "replay_id": replay_request.pk,
            "source_run_id": str(replay_request.source_run_id),
            "run_id": str(replay.pk),
            "execution_state": replay.execution_state,
            "status_url": f"/api/v1/runs/{replay.pk}/status/",
        }, status=202)
