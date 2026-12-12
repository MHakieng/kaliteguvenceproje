from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    renderer_classes,
)
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from .permissions import LocalTestPermission


@api_view(["GET"])
@authentication_classes([])
@permission_classes([LocalTestPermission])
@renderer_classes([JSONRenderer])
def capabilities(request):
    return Response({"capabilities": ["CREATE", "READ", "UPDATE", "DELETE"]})
