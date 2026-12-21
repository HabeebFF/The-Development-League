from django.contrib import admin

from .models import PartnerCall, PartnerKey


@admin.register(PartnerKey)
class PartnerKeyAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "level",
        "key_hint",
        "active",
        "expires_on",
        "revoked_at",
        "last_used_at",
    ]
    exclude = ["key_hash"]
    readonly_fields = ["key_hint", "created_at", "rotated_at", "last_used_at"]


@admin.register(PartnerCall)
class PartnerCallAdmin(admin.ModelAdmin):
    list_display = ["key", "path", "status", "cost", "at"]
    list_filter = ["key"]
