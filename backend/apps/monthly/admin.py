from django.contrib import admin

from .models import PredictionPrize, Road


@admin.register(Road)
class RoadAdmin(admin.ModelAdmin):
    list_display = ["name", "starts_on", "weeks", "tournament", "pool_naira", "seeded_at"]


@admin.register(PredictionPrize)
class PredictionPrizeAdmin(admin.ModelAdmin):
    list_display = ["month", "amount", "winner", "confirmed_at", "paid_at"]
