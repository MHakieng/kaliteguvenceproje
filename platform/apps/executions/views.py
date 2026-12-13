from rest_framework import generics, status
from rest_framework.response import Response

from .serializers import RunStartSerializer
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
