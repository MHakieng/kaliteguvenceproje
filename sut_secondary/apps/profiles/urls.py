from django.urls import path

from .views import MemberCreateView, MemberDetailView, MemberStatusView

urlpatterns = [
    path("members/", MemberCreateView.as_view(), name="member-create"),
    path("members/<uuid:pk>/", MemberDetailView.as_view(), name="member-detail"),
    path("members/<uuid:pk>/status/", MemberStatusView.as_view(), name="member-status"),
]
