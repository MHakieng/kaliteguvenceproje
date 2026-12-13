from rest_framework import generics
from rest_framework.generics import get_object_or_404

from .models import LifecyclePolicy
from .serializers import LifecyclePolicySerializer, PolicyRevisionSerializer


class PolicyListCreateView(generics.ListCreateAPIView):
    serializer_class = LifecyclePolicySerializer

    def get_queryset(self):
        return LifecyclePolicy.objects.filter(created_by=self.request.user).select_related("active_revision").order_by("id")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class PolicyRevisionCreateView(generics.CreateAPIView):
    serializer_class = PolicyRevisionSerializer

    def perform_create(self, serializer):
        policy = get_object_or_404(LifecyclePolicy, pk=self.kwargs["pk"], created_by=self.request.user)
        serializer.save(policy=policy)
