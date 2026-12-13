from django.urls import path

from .views import RunStartView

urlpatterns = [
    path("runs/", RunStartView.as_view(), name="run-start"),
]
