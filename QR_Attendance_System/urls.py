"""
URL configuration for the Sharnbasva University Smart QR Attendance Platform.
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

handler403 = "FacultyView.views.custom_403"
handler404 = "FacultyView.views.custom_404"
handler500 = "FacultyView.views.custom_500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            email_template_name="registration/password_reset_email.txt",
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(template_name="registration/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "password-reset/confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(template_name="registration/password_reset_confirm.html"),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(template_name="registration/password_reset_complete.html"),
        name="password_reset_complete",
    ),
    path("", include("FacultyView.urls")),
    path("", include("StudentView.urls")),
]
