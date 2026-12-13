from rest_framework import generics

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
