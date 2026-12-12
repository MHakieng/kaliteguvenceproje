from django.urls import path

from .views import capabilities

urlpatterns = [
    path("capabilities/", capabilities, name="test-control-capabilities"),
]
