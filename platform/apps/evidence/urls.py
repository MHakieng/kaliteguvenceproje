from django.urls import path

from .views import RunTimelineView

urlpatterns = [
    path("runs/<str:pk>/timeline/", RunTimelineView.as_view(), name="run-timeline"),
]
