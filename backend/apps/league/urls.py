from django.urls import path
from rest_framework.routers import SimpleRouter

from . import newteams, photo_requests, views

router = SimpleRouter(trailing_slash=False)
router.register("teams", views.PublicTeamViewSet, basename="team")
router.register("admin/teams", views.TeamAdminViewSet, basename="admin-team")
router.register("admin/team-aliases", views.TeamAliasViewSet, basename="admin-team-alias")
router.register("admin/players", views.PlayerAdminViewSet, basename="admin-player")
router.register("admin/rosters", views.RosterEntryViewSet, basename="admin-roster")
router.register("seasons", views.SeasonViewSet, basename="season")
router.register("match-days", views.MatchDayViewSet, basename="match-day")
router.register("matches", views.MatchViewSet, basename="match")
router.register("admin/scoring-rules", views.ScoringRuleViewSet, basename="admin-scoring-rule")
router.register("admin/seasons", views.SeasonAdminViewSet, basename="admin-season")
router.register("admin/stages", views.StageAdminViewSet, basename="admin-stage")
router.register("admin/groups", views.GroupAdminViewSet, basename="admin-group")
router.register("admin/match-days", views.MatchDayAdminViewSet, basename="admin-match-day")
router.register("admin/matches", views.MatchAdminViewSet, basename="admin-match")

urlpatterns = [
    *router.urls,
    path("awards", views.AwardsView.as_view(), name="awards"),
    path("team-awards/<slug:slug>", views.TeamAwardsView.as_view(), name="team-awards"),
    path("kills", views.KillsView.as_view(), name="kills"),
    path("map-stats", views.MapStatsView.as_view(), name="map-stats"),
    path("ratings", views.RatingsView.as_view(), name="ratings"),
    path(
        "ratings/player/<int:player_id>", views.PlayerRatingsView.as_view(), name="player-ratings"
    ),
    path("admin/ratings", views.RatingAdminView.as_view(), name="admin-ratings"),
    path("cards", views.CardsView.as_view(), name="cards"),
    path("cards/month", views.TeamOfMonthView.as_view(), name="cards-month"),
    path("cards/specials", views.CardSpecialsView.as_view(), name="cards-specials"),
    path("cards/<int:player_id>", views.PlayerCardView.as_view(), name="player-card"),
    path("teams/<slug:slug>/summary", views.TeamSummaryView.as_view(), name="team-summary"),
    path("teams/<slug:slug>/igl", views.TeamIglView.as_view(), name="team-igl"),
    path("teams/<slug:slug>/day-cards", views.TeamDayCardsView.as_view(), name="team-day-cards"),
    path("admin/cards", views.CardAdminView.as_view(), name="admin-cards"),
    path("me/new-team", newteams.MyNewTeamView.as_view(), name="me-new-team"),
    path("me/new-team/check", newteams.CheckNewTeamView.as_view(), name="me-new-team-check"),
    path("admin/new-teams", newteams.StaffNewTeamsView.as_view(), name="admin-new-teams"),
    path(
        "admin/new-teams/<slug:slug>/approve",
        newteams.StaffReviewTeamView.as_view(action="approve"),
        name="admin-new-team-approve",
    ),
    path(
        "admin/new-teams/<slug:slug>/reject",
        newteams.StaffReviewTeamView.as_view(action="reject"),
        name="admin-new-team-reject",
    ),
    path("teams/<slug:slug>/squad", newteams.SquadView.as_view(), name="team-squad"),
    path("me/card", photo_requests.MyCardView.as_view(), name="my-card"),
    path("me/card/photo", photo_requests.MyPhotoView.as_view(), name="my-card-photo"),
    path(
        "me/card/photo/current",
        photo_requests.MyCurrentPhotoView.as_view(),
        name="my-card-photo-current",
    ),
    path(
        "photo-requests/<int:pk>/image",
        photo_requests.PhotoRequestImageView.as_view(),
        name="photo-request-image",
    ),
    path(
        "admin/photo-requests",
        photo_requests.PhotoRequestAdminView.as_view(),
        name="admin-photo-requests",
    ),
    path(
        "admin/photo-requests/<int:pk>/<str:verdict>",
        photo_requests.PhotoRequestReviewView.as_view(),
        name="admin-photo-request-review",
    ),
]
