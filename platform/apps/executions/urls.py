from django.urls import path

from .views import RunCancelView, RunStartView, RunStatusView

urlpatterns = [
    path("runs/", RunStartView.as_view(), name="run-start"),
    path("runs/<str:pk>/status/", RunStatusView.as_view(), name="run-status"),
    path("runs/<str:pk>/cancel/", RunCancelView.as_view(), name="run-cancel"),
]
