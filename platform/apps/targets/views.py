from rest_framework import generics
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from .connection import check_target
from .models import TestTarget
from .serializers import TestTargetSerializer


class OwnerTargets:
    serializer_class = TestTargetSerializer

    def get_queryset(self):
        return TestTarget.objects.filter(owner=self.request.user).order_by("created_at", "id")


class TargetListCreateView(OwnerTargets, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class TargetDetailView(OwnerTargets, generics.RetrieveUpdateAPIView):
    http_method_names = ("get", "patch", "head", "options")



class TargetCheckConflict(APIException):
    status_code = 409
    default_detail = "Target configuration changed during the check. Run the check again."
    default_code = "target_changed"


class TargetCheckView(OwnerTargets, generics.GenericAPIView):
    def post(self, request, *args, **kwargs):
        target = self.get_object()
        if not target.enabled:
            raise ValidationError({"enabled": "Enable the target before checking it."})
        result = check_target(target)
        if result is None:
            raise TargetCheckConflict()
        return Response(result)
