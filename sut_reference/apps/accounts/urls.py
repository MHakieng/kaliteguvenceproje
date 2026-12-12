from django.urls import path

from .views import ProfileCreateView, ProfileDetailView

urlpatterns = [
    path("profiles/", ProfileCreateView.as_view(), name="profile-create"),
    path("profiles/<uuid:profile_id>/", ProfileDetailView.as_view(), name="profile-detail"),
]
