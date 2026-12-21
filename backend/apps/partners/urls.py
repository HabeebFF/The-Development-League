"""``/api/partner/v1/...``: the read-only partner API (a trailing slash is optional)."""

from django.urls import re_path

from . import views as v


def p(route: str, view, name: str):
    return re_path(rf"^{route}/?$", view.as_view(), name=name)


urlpatterns = [
    re_path(r"^$", v.IndexView.as_view(), name="partner-index"),
    p("seasons", v.SeasonsView, "partner-seasons"),
    p(r"seasons/(?P<slug>[-\w]+)", v.SeasonView, "partner-season"),
    p("tournaments", v.TournamentsView, "partner-tournaments"),
    p(r"tournaments/(?P<slug>[-\w]+)", v.TournamentView, "partner-tournament"),
    p("scrims", v.ScrimsView, "partner-scrims"),
    p("match-days", v.MatchDaysView, "partner-match-days"),
    p("matches", v.MatchesView, "partner-matches"),
    p(r"matches/(?P<pk>\d+)", v.MatchView, "partner-match"),
    p(r"matches/(?P<pk>\d+)/events", v.MatchEventsView, "partner-match-events"),
    p(r"matches/(?P<pk>\d+)/zones", v.MatchZonesView, "partner-match-zones"),
    p(r"matches/(?P<pk>\d+)/rotations", v.MatchRotationsView, "partner-match-rotations"),
    p(r"matches/(?P<pk>\d+)/tracks", v.MatchTracksView, "partner-match-tracks"),
    p("team-results", v.TeamResultsView, "partner-team-results"),
    p("player-results", v.PlayerResultsView, "partner-player-results"),
    p("standings", v.StandingsView, "partner-standings"),
    p("teams", v.TeamsView, "partner-teams"),
    p(r"teams/(?P<slug>[-\w]+)", v.TeamView, "partner-team"),
    p("players", v.PlayersView, "partner-players"),
    p(r"players/(?P<uid>-?\d+)", v.PlayerView, "partner-player"),
    p("leaders", v.LeadersView, "partner-leaders"),
    p("awards", v.AwardsView, "partner-awards"),
]
