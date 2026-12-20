from django.contrib import admin

from .models import SocialHandle, SocialPost, SocialSettings


@admin.register(SocialSettings)
class SocialSettingsAdmin(admin.ModelAdmin):
    list_display = ["hashtag", "instagram_handle", "tiktok_handle"]


@admin.register(SocialHandle)
class SocialHandleAdmin(admin.ModelAdmin):
    list_display = ["platform", "handle", "team", "player", "locked"]
    list_filter = ["platform", "locked"]
    search_fields = ["handle"]


@admin.register(SocialPost)
class SocialPostAdmin(admin.ModelAdmin):
    list_display = ["handle", "platform", "week", "status", "checked_by"]
    list_filter = ["platform", "status", "week"]
