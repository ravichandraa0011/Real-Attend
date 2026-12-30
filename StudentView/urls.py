from django.urls import path

from . import views

urlpatterns = [
    path("student/", views.student_portal_view, name="student_portal"),
    path("privacy/", views.privacy_notice_view, name="privacy_notice"),
    path("student/register/", views.student_register_view, name="student_register"),
    path("student-logout/", views.student_logout_view, name="student_logout"),
    path("checkin/<str:token>/", views.student_checkin, name="student_checkin"),
    path("receipt/<uuid:receipt_code>/", views.student_receipt, name="student_receipt"),
    path("student-login/", views.student_login_view, name="student_login"),
    path("student/login/", views.student_login_view, name="student_login_alias"),
    path("my-attendance/", views.my_attendance, name="my_attendance"),
    path("scan/", views.qr_scanner_view, name="qr_scanner"),
    path("leave/", views.submit_leave_view, name="submit_leave"),
    path("add_manually_post", views.add_manually_post, name="add_manually_post"),
    path("submitted", views.submitted, name="submitted"),
]
