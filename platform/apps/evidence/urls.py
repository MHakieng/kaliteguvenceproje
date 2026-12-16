from django.urls import path

from .views import RunReportView, RunTimelineView

urlpatterns = [
    path("runs/<str:pk>/timeline/", RunTimelineView.as_view(), name="run-timeline"),
    path("runs/<str:pk>/report/", RunReportView.as_view(), name="run-report"),
]
