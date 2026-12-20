from django.urls import path

from . import views

urlpatterns = [
    path("me/socials", views.MySocialsView.as_view(), name="my-socials"),
    path("teams/<slug:slug>/socials", views.TeamSocialsView.as_view(), name="team-socials"),
    path(
        "teams/<slug:slug>/socials/public", views.PublicHandlesView.as_view(), name="team-handles"
    ),
    path("socials/posts", views.PostsView.as_view(), name="social-posts"),
    path("socials/posts/<int:pk>", views.PostView.as_view(), name="social-post"),
    path("admin/socials/queue", views.StaffQueueView.as_view(), name="admin-socials-queue"),
    path(
        "admin/socials/posts/<int:pk>/review",
        views.StaffReviewView.as_view(),
        name="admin-socials-review",
    ),
    path(
        "admin/socials/settings", views.StaffSettingsView.as_view(), name="admin-socials-settings"
    ),
    path(
        "admin/socials/handles/<int:pk>",
        views.StaffHandleView.as_view(),
        name="admin-socials-handle",
    ),
    path(
        "admin/socials/posts/<int:pk>/flag",
        views.StaffFlagView.as_view(),
        name="admin-socials-flag",
    ),
    path("socials/posts/<int:pk>/report", views.ReportView.as_view(), name="social-report"),
    path("socials/connect", views.ConnectView.as_view(), name="social-connect"),
    path(
        "socials/connect/<str:platform>/callback",
        views.ConnectCallbackView.as_view(),
        name="social-connect-callback",
    ),
]
