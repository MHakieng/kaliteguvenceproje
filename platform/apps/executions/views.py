from rest_framework import generics, status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ExecutionState, RunStep, TestRun
from .serializers import RunStartSerializer
from .services.recovery import request_cancel
from .services.run_service import queue_run


class RunStartView(generics.GenericAPIView):
    serializer_class = RunStartSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = queue_run(requested_by=request.user, **serializer.validated_data)
        return Response({
            "run_id": str(run.pk), "execution_state": run.execution_state,
            "status_url": f"/api/v1/runs/{run.pk}/status/",
        }, status=status.HTTP_202_ACCEPTED)

def _run_status(run):
    return {
        "run_id": str(run.pk), "execution_state": run.execution_state,
        "test_outcome": run.test_outcome, "cancel_requested": run.cancel_requested_at is not None,
        "terminal_reason": run.terminal_reason, "cleanup_state": run.cleanup_state,
        "cleanup_result": (
            {key: value for key, value in run.cleanup_result.items() if key != "event_trace"}
            if run.cleanup_result is not None else None
        ),
        "progress": {
            "total": run.steps.count(),
            "finished": run.steps.exclude(status__in=(RunStep.Status.PENDING, RunStep.Status.RUNNING)).count(),
        },
    }


class RunStatusView(APIView):
    def get(self, request, pk):
        run = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        return Response(_run_status(run))


class RunCancelView(APIView):
    def post(self, request, pk):
        run = request_cancel(pk, request.user)
        code = status.HTTP_200_OK if run.execution_state == ExecutionState.CANCELLED else status.HTTP_202_ACCEPTED
        return Response(_run_status(run), status=code)
