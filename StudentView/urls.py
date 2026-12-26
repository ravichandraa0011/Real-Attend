from django.urls import path

from . import views

urlpatterns = [
    path("checkin/<str:token>/", views.student_checkin, name="student_checkin"),
    path("receipt/<uuid:receipt_code>/", views.student_receipt, name="student_receipt"),
    path("student-login/", views.student_login_view, name="student_login"),
    path("my-attendance/", views.my_attendance, name="my_attendance"),
    path("scan/", views.qr_scanner_view, name="qr_scanner"),
    path("leave/", views.submit_leave_view, name="submit_leave"),
    path("add_manually_post", views.add_manually_post, name="add_manually_post"),
    path("submitted", views.submitted, name="submitted"),
]
