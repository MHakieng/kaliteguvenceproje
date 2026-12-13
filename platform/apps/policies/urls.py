from django.urls import path

from .views import PolicyListCreateView, PolicyRevisionCreateView

urlpatterns = [
    path("policies/", PolicyListCreateView.as_view(), name="policy-list-create"),
    path("policies/<str:pk>/revisions/", PolicyRevisionCreateView.as_view(), name="policy-revision-create"),
]
