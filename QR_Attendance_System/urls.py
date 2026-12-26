"""
URL configuration for the Sharnbasva University Smart QR Attendance Platform.
"""
from django.contrib import admin
from django.urls import include, path

handler403 = "FacultyView.views.custom_403"
handler404 = "FacultyView.views.custom_404"
handler500 = "FacultyView.views.custom_500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("FacultyView.urls")),
    path("", include("StudentView.urls")),
]
