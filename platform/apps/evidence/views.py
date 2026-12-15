from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.executions.models import TestRun

from .services.timeline import build_timeline


class RunTimelineView(APIView):
    def get(self, request, pk):
        run = get_object_or_404(TestRun, pk=pk, requested_by=request.user)
        return Response(build_timeline(run))
