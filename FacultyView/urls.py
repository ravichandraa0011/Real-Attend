from django.http import HttpResponse
from django.urls import path

from . import views

urlpatterns = [
    path("favicon.ico", lambda r: HttpResponse(status=204), name="favicon"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("faculty/register/", views.faculty_register_view, name="faculty_register"),
    path("approvals/", views.faculty_approvals_view, name="faculty_approvals"),
    path("media-private/leave/<uuid:leave_id>/", views.serve_leave_doc, name="serve_leave_doc"),
    path("media-private/student/<str:s_roll>/photo/", views.serve_student_photo, name="serve_student_photo"),
    path("media-private/record/<uuid:receipt_code>/selfie/", views.serve_record_selfie, name="serve_record_selfie"),
    path("media-private/faculty-app/<int:app_id>/photo/", views.serve_faculty_app_photo, name="serve_faculty_app_photo"),
    path("", views.faculty_dashboard, name="faculty_view"),
    path("projector/<uuid:session_id>/", views.projector_view, name="projector_view"),
    path("history/", views.history_view, name="history_view"),
    path("roster/", views.roster_view, name="roster_view"),
    path("roster/sample-csv/", views.download_sample_csv, name="download_sample_csv"),
    path("roster/export-shortage/", views.export_shortage_csv, name="export_shortage_csv"),
    path("leaves/", views.leaves_view, name="leaves_view"),
    path("analytics/", views.analytics_view, name="analytics_view"),
    path("alerts/", views.alerts_view, name="alerts_view"),
    path("audit/", views.audit_log_view, name="audit_log_view"),
    path("system/", views.system_status_view, name="system_status"),
    path("students/<str:s_roll>/notice/", views.student_notice_view, name="student_notice"),
    path("sessions/<uuid:session_id>/report/", views.session_report_view, name="session_report"),
    path("add_manually", views.add_manually, name="add_manually"),
    # PWA manifest & service worker
    path("manifest.webmanifest", views.pwa_manifest, name="pwa_manifest"),
    path("sw.js", views.pwa_service_worker, name="pwa_service_worker"),
    # Health check & Command Palette search
    path("api/health/", views.api_health, name="api_health"),
    path("api/command-search/", views.api_command_search, name="api_command_search"),
    path("api/backup/json/", views.api_backup_json, name="api_backup_json"),
    # Protected APIs
    path("api/sessions/start/", views.api_start_session, name="api_start_session"),
    path("api/sessions/<uuid:session_id>/state/", views.api_session_state, name="api_session_state"),
    path("api/sessions/<uuid:session_id>/qr/", views.api_session_qr, name="api_session_qr"),
    path("api/sessions/<uuid:session_id>/rotate/", views.api_rotate_qr, name="api_rotate_qr"),
    path("api/sessions/<uuid:session_id>/extend/", views.api_extend_session, name="api_extend_session"),
    path("api/sessions/<uuid:session_id>/clone/", views.api_clone_session, name="api_clone_session"),
    path("api/sessions/<uuid:session_id>/pin/regenerate/", views.api_regenerate_pin, name="api_regenerate_pin"),
    path("api/sessions/<uuid:session_id>/end/", views.api_end_session, name="api_end_session"),
    path("api/sessions/<uuid:session_id>/reopen/", views.api_reopen_session, name="api_reopen_session"),
    path("api/sessions/<uuid:session_id>/delete/", views.api_delete_session, name="api_delete_session"),
    path("api/sessions/<uuid:session_id>/simulate/", views.api_simulate_checkin, name="api_simulate_checkin"),
    path("api/sessions/<uuid:session_id>/toggle/", views.api_toggle_student, name="api_toggle_student"),
    path("api/sessions/<uuid:session_id>/bulk/", views.api_bulk_action, name="api_bulk_action"),
    path("api/sessions/<uuid:session_id>/export/", views.api_export_csv, name="api_export_csv"),
]
