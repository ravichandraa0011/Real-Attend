from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("", views.faculty_dashboard, name="faculty_view"),
    path("projector/<uuid:session_id>/", views.projector_view, name="projector_view"),
    path("history/", views.history_view, name="history_view"),
    path("roster/", views.roster_view, name="roster_view"),
    path("roster/sample-csv/", views.download_sample_csv, name="download_sample_csv"),
    path("roster/export-shortage/", views.export_shortage_csv, name="export_shortage_csv"),
    path("sessions/<uuid:session_id>/report/", views.session_report_view, name="session_report"),
    path("add_manually", views.add_manually, name="add_manually"),
    # Health check (public, lightweight)
    path("api/health/", views.api_health, name="api_health"),
    path("api/backup/json/", views.api_backup_json, name="api_backup_json"),
    # Protected APIs
    path("api/sessions/start/", views.api_start_session, name="api_start_session"),
    path("api/sessions/<uuid:session_id>/state/", views.api_session_state, name="api_session_state"),
    path("api/sessions/<uuid:session_id>/qr/", views.api_session_qr, name="api_session_qr"),
    path("api/sessions/<uuid:session_id>/rotate/", views.api_rotate_qr, name="api_rotate_qr"),
    path("api/sessions/<uuid:session_id>/extend/", views.api_extend_session, name="api_extend_session"),
    path("api/sessions/<uuid:session_id>/pin/regenerate/", views.api_regenerate_pin, name="api_regenerate_pin"),
    path("api/sessions/<uuid:session_id>/end/", views.api_end_session, name="api_end_session"),
    path("api/sessions/<uuid:session_id>/reopen/", views.api_reopen_session, name="api_reopen_session"),
    path("api/sessions/<uuid:session_id>/delete/", views.api_delete_session, name="api_delete_session"),
    path("api/sessions/<uuid:session_id>/toggle/", views.api_toggle_student, name="api_toggle_student"),
    path("api/sessions/<uuid:session_id>/bulk/", views.api_bulk_action, name="api_bulk_action"),
    path("api/sessions/<uuid:session_id>/export/", views.api_export_csv, name="api_export_csv"),
]
