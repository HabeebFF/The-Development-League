from django.urls import path

from . import views

urlpatterns = [
    path("monthly", views.CurrentRoadView.as_view(), name="monthly"),
    path("monthly/roads/<slug:slug>", views.RoadView.as_view(), name="monthly-road"),
    path("admin/monthly/roads", views.StaffRoadsView.as_view(), name="admin-monthly-roads"),
    path(
        "admin/monthly/roads/<slug:slug>", views.StaffRoadView.as_view(), name="admin-monthly-road"
    ),
    path(
        "admin/monthly/roads/<slug:slug>/seed",
        views.StaffSeedView.as_view(),
        name="admin-monthly-seed",
    ),
    path(
        "admin/monthly/tournament",
        views.StaffNewTournamentView.as_view(),
        name="admin-monthly-tournament",
    ),
]
