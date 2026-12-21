from django.urls import path

from . import staff

urlpatterns = [
    path("admin/partners", staff.StaffPartnersView.as_view(), name="admin-partners"),
    path("admin/partners/<int:pk>", staff.StaffPartnerView.as_view(), name="admin-partner"),
    path(
        "admin/partners/<int:pk>/rotate",
        staff.StaffRotateView.as_view(),
        name="admin-partner-rotate",
    ),
    path(
        "admin/partners/<int:pk>/usage", staff.StaffUsageView.as_view(), name="admin-partner-usage"
    ),
]
