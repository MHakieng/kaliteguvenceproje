from django.urls import path

from .views import RunReplayView, RunReportView, RunTimelineView

urlpatterns = [
    path("runs/<str:pk>/timeline/", RunTimelineView.as_view(), name="run-timeline"),
    path("runs/<str:pk>/report/", RunReportView.as_view(), name="run-report"),
    path("runs/<str:pk>/replay/", RunReplayView.as_view(), name="run-replay"),
]
