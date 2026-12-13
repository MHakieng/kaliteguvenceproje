from rest_framework import generics
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer

from .models import Member
from .serializers import MemberSerializer


class MemberViewMixin:
    queryset = Member.objects.all()
    serializer_class = MemberSerializer
    parser_classes = (JSONParser,)
    renderer_classes = (JSONRenderer,)


class MemberCreateView(MemberViewMixin, generics.CreateAPIView):
    pass


class MemberStatusView(MemberViewMixin, generics.RetrieveAPIView):
    pass


class MemberDetailView(MemberViewMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ("patch", "delete", "options")
