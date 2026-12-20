from django.contrib import admin

from .models import Road


@admin.register(Road)
class RoadAdmin(admin.ModelAdmin):
    list_display = ["name", "starts_on", "weeks", "tournament", "pool_naira", "seeded_at"]
