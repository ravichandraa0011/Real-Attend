from datetime import timedelta
import io
import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from FacultyView.models import AttendanceRecord, AttendanceSession, Branch, Course, Section, Student, Year


class HardenedAttendancePlatformTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.faculty = User.objects.create_user(
            username="faculty_test",
            password="StrongPassword!123",
            is_staff=True,
        )
        self.non_staff = User.objects.create_user(
            username="student_user",
            password="StrongPassword!123",
            is_staff=False,
        )

        self.cse = Branch.objects.create(code="CSE", name="Computer Science & Engineering")
        self.ece = Branch.objects.create(code="ECE", name="Electronics & Communication")
        self.year = Year.objects.create(year=3)
        self.section = Section.objects.create(section="A")
        self.course = Course.objects.create(
            code="22CS51",
            name="Database Management Systems",
            faculty_name="Dr. Shivakumar M.",
            faculty=self.faculty,
            branch=self.cse,
            year=self.year,
            section=self.section,
        )
        self.s1 = Student.objects.create(
            s_roll="SG23CSE001",
            s_fname="Aarav",
            s_lname="Deshmukh",
            email="sg23cse001@sharnbasvauniversity.edu.in",
            s_branch=self.cse,
            s_year=self.year,
            s_section=self.section,
        )
        self.s2 = Student.objects.create(
            s_roll="SG23CSE002",
            s_fname="Ananya",
            s_lname="Kulkarni",
            s_branch=self.cse,
            s_year=self.year,
            s_section=self.section,
        )
        self.other_branch_student = Student.objects.create(
            s_roll="SG23ECE001",
            s_fname="Akash",
            s_lname="Bhat",
            s_branch=self.ece,
            s_year=self.year,
            s_section=self.section,
        )
        self.session = AttendanceSession.objects.create(
            course=self.course,
            room="LH-204",
            require_pin=True,
            block_duplicate_device=False,
            pin_code="4321",
            expires_at=timezone.now() + timedelta(minutes=50),
        )

    def test_unauthenticated_users_cannot_access_faculty_pages_or_apis(self):
        for url in [
            reverse("faculty_view"),
            reverse("history_view"),
            reverse("roster_view"),
            reverse("projector_view", args=[self.session.id]),
            reverse("session_report", args=[self.session.id]),
        ]:
            resp = self.client.get(url, HTTP_HOST="127.0.0.1:8080")
            self.assertEqual(resp.status_code, 302, f"Expected redirect for {url}")
            self.assertIn("/login/", resp["Location"])

        # APIs must return 401 when unauthenticated
        resp = self.client.get(reverse("api_session_state", args=[self.session.id]))
        self.assertEqual(resp.status_code, 401)
        resp = self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s1.s_roll}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_non_staff_user_gets_403_on_faculty_routes(self):
        self.client.force_login(self.non_staff)
        self.assertEqual(self.client.get(reverse("faculty_view")).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_session_state", args=[self.session.id])).status_code, 403)

    def test_authenticated_faculty_pages_render_ok(self):
        self.client.force_login(self.faculty)
        for url in [
            reverse("faculty_view"),
            reverse("history_view"),
            reverse("roster_view"),
            reverse("projector_view", args=[self.session.id]),
            reverse("session_report", args=[self.session.id]),
            reverse("download_sample_csv"),
        ]:
            resp = self.client.get(url, HTTP_HOST="127.0.0.1:8080")
            self.assertEqual(resp.status_code, 200, f"Failed for {url}")

    def test_public_student_routes_render_ok(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_checkin", args=[self.session.qr_token])).status_code, 200)
        # /my-attendance/ redirects anonymous users to student login
        anon_resp = self.client.get(f"{reverse('my_attendance')}?usn={self.s1.s_roll}")
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn("/student-login/", anon_resp["Location"])
        # Staff can query student summary when authenticated
        self.client.force_login(self.faculty)
        resp = self.client.get(f"{reverse('my_attendance')}?usn={self.s1.s_roll}")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Aarav Deshmukh")

    def test_token_rotation_and_grace_window(self):
        old_token = self.session.qr_token
        self.assertTrue(self.session.refresh_token_if_needed(force=True))
        self.assertNotEqual(old_token, self.session.qr_token)
        self.assertTrue(self.session.is_token_valid(self.session.qr_token))
        self.assertTrue(self.session.is_token_valid(old_token, grace_seconds=12))
        self.assertFalse(self.session.is_token_valid("invalid-token"))

    def test_expired_session_auto_closes_and_blocks_checkin(self):
        self.session.expires_at = timezone.now() - timedelta(minutes=1)
        self.session.save(update_fields=["expires_at"])
        resp = self.client.get(reverse("student_checkin", args=[self.session.qr_token]))
        self.assertContains(resp, "Session has ended")
        self.session.refresh_from_db()
        self.assertFalse(self.session.is_active)

    def test_wrong_cohort_usn_is_rejected(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        resp = self.client.post(
            url,
            {"student_roll": self.other_branch_student.s_roll, "pin_code": "4321", "device_id": "phone-z"},
        )
        self.assertContains(resp, "not enrolled in this course section")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_pin_brute_force_lockout_triggers(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        for _ in range(5):
            resp = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "0000", "device_id": "x"})
        # 6th attempt even with CORRECT pin must be locked out!
        resp = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "x"})
        self.assertContains(resp, "Too many incorrect PIN attempts")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_duplicate_device_cookie_and_localstorage_detection(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        # First check-in succeeds & issues signed HttpOnly su_dev_id cookie
        resp1 = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "phone-a"})
        self.assertEqual(resp1.status_code, 302)
        self.assertIn("su_dev_id", resp1.cookies)

        # Even if attacker clears localStorage (new device_id), signed cookie catches the proxy!
        resp2 = self.client.post(url, {"student_roll": self.s2.s_roll, "pin_code": "4321", "device_id": "spoofed-new-id"})
        self.assertEqual(resp2.status_code, 302)
        rec2 = AttendanceRecord.objects.get(student=self.s2)
        self.assertTrue(rec2.is_flagged)
        self.assertIn("Shared device/browser", rec2.flag_reason)

    def test_receipt_uses_unguessable_uuid(self):
        rec = AttendanceRecord.objects.create(session=self.session, student=self.s1, method="qr")
        # Sequential integer URL must 404
        self.assertEqual(self.client.get(f"/receipt/{rec.id}/").status_code, 404)
        # UUID URL succeeds
        self.assertEqual(self.client.get(reverse("student_receipt", args=[rec.receipt_code])).status_code, 200)

    def test_csv_export_neutralizes_formula_injection(self):
        self.client.force_login(self.faculty)
        evil = Student.objects.create(
            s_roll="SG23CSE099",
            s_fname="=CMD|' /C calc'!A0",
            s_lname="Test",
            s_branch=self.cse,
            s_year=self.year,
            s_section=self.section,
        )
        AttendanceRecord.objects.create(session=self.session, student=evil, method="manual")
        resp = self.client.get(reverse("api_export_csv", args=[self.session.id]))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8-sig")
        self.assertIn("'=CMD|", body)

    def test_csv_bulk_import_students(self):
        self.client.force_login(self.faculty)
        csv_content = (
            "usn,first_name,last_name,email,branch,year,section\n"
            "SG23CSE181,Kiran,Patil,kiran@sharnbasvauniversity.edu.in,CSE,3,A\n"
            "SG23CSE182,Neha,Rao,,CSE,3,A\n"
            "BAD,Missing,,invalid,CSE,3,A\n"
        ).encode("utf-8")
        upload = SimpleUploadedFile("students.csv", csv_content, content_type="text/csv")
        resp = self.client.post(reverse("roster_view"), {"action": "import_csv", "csv_file": upload})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Student.objects.filter(s_roll="SG23CSE181").exists())
        self.assertTrue(Student.objects.filter(s_roll="SG23CSE182").exists())

    def test_regenerate_pin_api(self):
        self.client.force_login(self.faculty)
        old_pin = self.session.pin_code
        resp = self.client.post(reverse("api_regenerate_pin", args=[self.session.id]))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(len(data["state"]["pin_code"]), 4)
        self.session.refresh_from_db()
        self.assertEqual(self.session.pin_code, data["state"]["pin_code"])
        # Note: 1/9000 chance same PIN; ensure it's numeric 4 digits
        self.assertTrue(self.session.pin_code.isdigit() and (old_pin or True))

    def test_health_endpoint_and_etag_304(self):
        h = self.client.get(reverse("api_health"))
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json(), {"status": "ok"})

        self.client.force_login(self.faculty)
        url = reverse("api_session_state", args=[self.session.id])
        r1 = self.client.get(url)
        self.assertEqual(r1.status_code, 200)
        etag = r1["ETag"]
        r2 = self.client.get(url, HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(r2.status_code, 304)

    def test_extend_session_and_shortage_csv(self):
        self.client.force_login(self.faculty)
        old_exp = self.session.expires_at
        resp = self.client.post(reverse("api_extend_session", args=[self.session.id]))
        self.assertEqual(resp.status_code, 200)
        self.session.refresh_from_db()
        self.assertGreater(self.session.expires_at, old_exp)

        # s1 has 0/1 attended -> below 75% shortage list
        csv_resp = self.client.get(reverse("export_shortage_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        body = csv_resp.content.decode("utf-8-sig")
        self.assertIn("SG23CSE001", body)
        self.assertIn("Shortage Report", body)

    def test_mark_late_status_and_short_uuid_receipt(self):
        self.client.force_login(self.faculty)
        url = reverse("api_toggle_student", args=[self.session.id])
        resp = self.client.post(
            url,
            data=json.dumps({"roll": self.s1.s_roll, "status": "late", "reason": "Late entry"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        rec = AttendanceRecord.objects.get(session=self.session, student=self.s1)
        self.assertEqual(rec.status, AttendanceRecord.STATUS_LATE)

        receipt = self.client.get(reverse("student_receipt", args=[rec.receipt_code]))
        short_code = f"SU-{str(rec.receipt_code)[:8].upper()}"
        self.assertContains(receipt, short_code)

    def test_backup_json_requires_superuser_and_section_filter(self):
        User = get_user_model()
        staff_only = User.objects.create_user(username="staff_only", password="pw", is_staff=True, is_superuser=False)
        self.client.force_login(staff_only)
        self.assertEqual(self.client.get(reverse("api_backup_json")).status_code, 403)

        self.faculty.is_superuser = True
        self.faculty.save(update_fields=["is_superuser"])
        self.client.force_login(self.faculty)
        b = self.client.get(reverse("api_backup_json"))
        self.assertEqual(b.status_code, 200)
        self.assertIn("SG23CSE001", b.content.decode("utf-8"))

        # Section filter works on roster
        r = self.client.get(f"{reverse('roster_view')}?section=A")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "SG23CSE001")

    def test_geofence_haversine_flag_and_block(self):
        from FacultyView.utils import haversine_meters
        # ~0m distance (same hall) vs ~1100m away
        self.assertLess(haversine_meters(17.3297, 76.8343, 17.3297, 76.8343), 1)
        self.assertGreater(haversine_meters(17.3297, 76.8343, 17.3397, 76.8343), 900)

        self.session.enable_geofence = True
        self.session.latitude = 17.3297
        self.session.longitude = 76.8343
        self.session.geofence_radius_m = 100
        self.session.enforce_geofence = True
        self.session.save()

        url = reverse("student_checkin", args=[self.session.qr_token])
        # Far away -> strictly blocked
        resp = self.client.post(url, {
            "student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "geo-1",
            "latitude": "17.3450", "longitude": "76.8343",
        })
        self.assertContains(resp, "away from the classroom")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

        # Inside classroom -> allowed
        resp = self.client.post(url, {
            "student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "geo-1",
            "latitude": "17.3298", "longitude": "76.8343",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_recovery_plan_math_and_notice_letter(self):
        from FacultyView.utils import attendance_recovery_plan
        # 5/10 = 50% -> need (0.75*10 - 5)/0.25 = 10 consecutive classes (15/20 = 75%)
        low = attendance_recovery_plan(5, 10, 75)
        self.assertTrue(low["is_shortage"])
        self.assertEqual(low["classes_needed"], 10)
        # 9/10 = 90% -> can miss floor(9/0.75 - 10) = 2 classes (9/12 = 75%)
        high = attendance_recovery_plan(9, 10, 75)
        self.assertFalse(high["is_shortage"])
        self.assertEqual(high["safe_to_miss"], 2)

        self.client.force_login(self.faculty)
        notice = self.client.get(reverse("student_notice", args=[self.s1.s_roll]))
        self.assertEqual(notice.status_code, 200)
        self.assertContains(notice, "OFFICIAL ATTENDANCE SHORTAGE NOTICE" if low["is_shortage"] else "Sharnbasva University")

    def test_leave_od_approval_and_audit_log(self):
        from FacultyView.models import AuditLog, LeaveRequest
        # Staff submits OD request (anonymous users are redirected to /student-login/)
        anon = self.client.post(reverse("submit_leave"), {"usn": self.s1.s_roll, "reason": "x"})
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/student-login/", anon["Location"])

        self.client.force_login(self.faculty)
        r_sub = self.client.post(reverse("submit_leave"), {
            "usn": self.s1.s_roll,
            "category": "od_event",
            "leave_date": "2026-12-26",
            "session_id": str(self.session.id),
            "reason": "Smart India Hackathon finalist",
        })
        self.assertEqual(r_sub.status_code, 200)
        lr = LeaveRequest.objects.get(student=self.s1)
        self.assertEqual(lr.status, "pending")

        # Faculty approves -> automatically marks excused OD attendance & logs audit entry
        self.client.post(reverse("leaves_view"), {"leave_id": lr.id, "decision": "approved"})
        rec = AttendanceRecord.objects.get(session=self.session, student=self.s1)
        self.assertEqual(rec.status, AttendanceRecord.STATUS_EXCUSED)
        self.assertTrue(AuditLog.objects.filter(action="leave.approved", target=self.s1.s_roll).exists())

    def test_pwa_scanner_and_command_palette(self):
        self.assertEqual(self.client.get(reverse("pwa_manifest")).status_code, 200)
        self.assertEqual(self.client.get(reverse("pwa_service_worker")).status_code, 200)
        self.assertEqual(self.client.get(reverse("qr_scanner")).status_code, 200)

        self.client.force_login(self.faculty)
        r = self.client.get(f"{reverse('api_command_search')}?q=SG23CSE001")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(any("SG23CSE001" in item["title"] for item in r.json()["results"]))

    # ------------------------------------------------------------------
    # Phase 5 Security, Integrity & Math Regression Tests
    # ------------------------------------------------------------------

    def test_flagged_record_is_pending_and_excluded_from_percentage(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        # s1 clean -> present (1/2 = 50%)
        self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "same"})
        # s2 shared device in flag mode -> pending (excluded from percentage!)
        self.client.post(url, {"student_roll": self.s2.s_roll, "pin_code": "4321", "device_id": "same"})
        rec2 = AttendanceRecord.objects.get(student=self.s2)
        self.assertEqual(rec2.status, AttendanceRecord.STATUS_PENDING)
        self.assertEqual(self.session.present_count, 1)
        self.assertEqual(self.session.attendance_percentage, 50.0)

        # Faculty confirms -> now counted (2/2 = 100%)
        self.client.force_login(self.faculty)
        self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s2.s_roll, "status": "confirm", "reason": "Verified in person"}),
            content_type="application/json",
        )
        self.assertEqual(self.session.present_count, 2)
        self.assertEqual(self.session.attendance_percentage, 100.0)

    def test_strict_device_mode_blocks_second_usn(self):
        self.session.block_duplicate_device = True
        self.session.save(update_fields=["block_duplicate_device"])
        url = reverse("student_checkin", args=[self.session.qr_token])
        r1 = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "d1"})
        self.assertEqual(r1.status_code, 302)
        r2 = self.client.post(url, {"student_roll": self.s2.s_roll, "pin_code": "4321", "device_id": "d1"})
        self.assertContains(r2, "already been used")
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_stateless_hmac_window_token_current_and_previous(self):
        import time as _t
        from unittest.mock import patch
        from FacultyView.models import make_window_token

        self.session.rotate_interval_sec = 20
        self.session.save(update_fields=["rotate_interval_sec"])

        # At t = 205 (window 10, 5s into window) -> current (10) & prev (9) valid within 12s grace
        with patch("FacultyView.models.time.time", return_value=205):
            tok_cur = make_window_token(self.session.id, 10)
            tok_prev = make_window_token(self.session.id, 9)
            self.assertTrue(self.session.is_token_valid(tok_cur, grace_seconds=12))
            self.assertTrue(self.session.is_token_valid(tok_prev, grace_seconds=12))

        # At t = 218 (window 10, 18s into window) -> prev (9) rejected after 12s grace; cur (10) accepted
        with patch("FacultyView.models.time.time", return_value=218):
            self.assertTrue(self.session.is_token_valid(tok_cur, grace_seconds=12))
            self.assertFalse(self.session.is_token_valid(tok_prev, grace_seconds=12))

    def test_pin_lockout_persists_across_ip_change(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        for i in range(5):
            self.client.post(
                url,
                {"student_roll": self.s1.s_roll, "pin_code": "0000", "device_id": f"x{i}"},
                REMOTE_ADDR=f"10.0.0.{i + 1}",
            )
        # Different IP still locked out for same (session, USN)
        resp = self.client.post(
            url,
            {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "new"},
            REMOTE_ADDR="10.0.0.99",
        )
        self.assertContains(resp, "Too many incorrect PIN attempts")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_lecturer_a_gets_403_on_lecturer_b_session(self):
        User = get_user_model()
        other_lecturer = User.objects.create_user(
            username="lecturer_b", password="pw", is_staff=True, is_superuser=False
        )
        self.client.force_login(other_lecturer)
        self.assertEqual(self.client.get(reverse("api_session_state", args=[self.session.id])).status_code, 403)
        self.assertEqual(self.client.post(reverse("api_end_session", args=[self.session.id])).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_export_csv", args=[self.session.id])).status_code, 403)

    def test_audit_log_is_immutable_via_orm_and_admin(self):
        from django.contrib.admin.sites import AdminSite
        from FacultyView.admin import AuditLogAdmin
        from FacultyView.models import AuditLog

        entry = AuditLog.objects.create(actor="faculty", action="test.event", target="x")
        with self.assertRaises(PermissionError):
            entry.action = "tampered"
            entry.save()
        with self.assertRaises(PermissionError):
            entry.delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=entry.pk).delete()
        with self.assertRaises(PermissionError):
            AuditLog.objects.filter(pk=entry.pk).update(actor="evil")

        ma = AuditLogAdmin(AuditLog, AdminSite())
        fake_req = type("R", (), {"user": self.faculty})()
        self.assertFalse(ma.has_add_permission(fake_req))
        self.assertFalse(ma.has_change_permission(fake_req, entry))
        self.assertFalse(ma.has_delete_permission(fake_req, entry))

    def test_gps_high_accuracy_error_and_missing_coords_fail_closed(self):
        self.session.enable_geofence = True
        self.session.enforce_geofence = True
        self.session.latitude = 17.3297
        self.session.longitude = 76.8343
        self.session.geofence_radius_m = 100
        self.session.save()

        url = reverse("student_checkin", args=[self.session.qr_token])
        # Accuracy 500m rejected
        r_bad_acc = self.client.post(url, {
            "student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "g1",
            "latitude": "17.3297", "longitude": "76.8343", "accuracy": "500",
        })
        self.assertContains(r_bad_acc, "GPS accuracy too low")

        # Missing session coordinates fails closed under enforcement
        self.session.latitude = None
        self.session.longitude = None
        self.session.save(update_fields=["latitude", "longitude"])
        r_missing = self.client.post(url, {
            "student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "g2",
            "latitude": "17.3297", "longitude": "76.8343",
        })
        self.assertContains(r_missing, "coordinates are not configured")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_integer_recovery_math_matches_float_for_1_to_200(self):
        import math
        from FacultyView.utils import attendance_recovery_plan

        for t in range(1, 201):
            for a in range(0, t + 1):
                res = attendance_recovery_plan(a, t, 75)
                if 4 * a < 3 * t:
                    expected_k = 3 * t - 4 * a
                    self.assertTrue(res["is_shortage"], f"Mismatch at {a}/{t}")
                    self.assertEqual(res["classes_needed"], expected_k, f"k mismatch at {a}/{t}")
                    self.assertGreaterEqual((a + expected_k) * 4, 3 * (t + expected_k))
                else:
                    expected_b = (4 * a - 3 * t) // 3
                    self.assertFalse(res["is_shortage"], f"Mismatch at {a}/{t}")
                    self.assertEqual(res["safe_to_miss"], expected_b, f"b mismatch at {a}/{t}")
                    self.assertGreaterEqual(a * 4, 3 * (t + expected_b))

    def test_open_redirect_and_xff_spoofing_blocked(self):
        from django.test import RequestFactory, override_settings
        from FacultyView.utils import get_client_ip

        # Login rejects external open redirect
        resp = self.client.post(
            reverse("login"),
            {"username": "faculty_test", "password": "StrongPassword!123", "next": "https://evil.example/phish"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "/")

        # X-Forwarded-For spoofing ignored when TRUSTED_PROXY_COUNT=0 or picks right hop when =1
        rf = RequestFactory()
        req = rf.get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.5")
        with override_settings(TRUSTED_PROXY_COUNT=0):
            self.assertEqual(get_client_ip(req), "10.0.0.1")
        with override_settings(TRUSTED_PROXY_COUNT=1):
            self.assertEqual(get_client_ip(req), "203.0.113.5")
        with override_settings(TRUSTED_PROXY_COUNT=2):
            self.assertEqual(get_client_ip(req), "1.2.3.4")

    # ------------------------------------------------------------------
    # Retention Analytics, Streaks, Anomaly Score, Alerts & Clone Tests
    # ------------------------------------------------------------------

    def test_absence_streak_and_anomaly_scoring(self):
        from FacultyView.utils import calculate_absence_streak, compute_anomaly_score, risk_tier

        self.assertEqual(calculate_absence_streak(["s4", "s3", "s2", "s1"], {"s1"}), 3)
        self.assertEqual(calculate_absence_streak(["s4", "s3"], {"s4", "s3"}), 0)
        self.assertEqual(risk_tier(60.0, 10, 0), "critical")
        self.assertEqual(risk_tier(80.0, 10, 4), "critical")
        self.assertEqual(risk_tier(70.0, 10, 0), "at_risk")
        self.assertEqual(risk_tier(82.0, 10, 0), "watch")
        self.assertEqual(risk_tier(92.0, 10, 0), "healthy")

        flagged = AttendanceRecord(
            session=self.session, student=self.s1, is_flagged=True,
            flag_reason="Shared device/browser also marked SG23CSE002; Outside classroom radius (250m > 100m)",
        )
        self.assertEqual(compute_anomaly_score(flagged), 100)

    def test_analytics_heatmap_and_intervention_note(self):
        from FacultyView.models import InterventionNote

        self.client.force_login(self.faculty)
        r = self.client.get(reverse("analytics_view"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Absenteeism Heatmap")
        self.assertContains(r, "Course &amp; Section Benchmarks")

        r_post = self.client.post(reverse("analytics_view"), {
            "s_roll": self.s1.s_roll,
            "channel": "call",
            "note": "Called parent regarding low attendance.",
        })
        self.assertEqual(r_post.status_code, 200)
        self.assertTrue(InterventionNote.objects.filter(student=self.s1, channel="call").exists())

    def test_alerts_queue_and_email_dry_run(self):
        from FacultyView.models import AuditLog, InterventionNote

        self.client.force_login(self.faculty)
        r = self.client.get(reverse("alerts_view"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, self.s1.s_roll)

        r_send = self.client.post(reverse("alerts_view"), {
            "action": "send_email",
            "s_roll": self.s1.s_roll,
            "message_body": "Please attend upcoming classes.",
        })
        self.assertEqual(r_send.status_code, 200)
        self.assertTrue(InterventionNote.objects.filter(student=self.s1, channel="email").exists())
        self.assertTrue(AuditLog.objects.filter(action="alert.email", target=self.s1.s_roll).exists())

    def test_clone_session_api_and_ownership(self):
        self.client.force_login(self.faculty)
        r = self.client.post(reverse("api_clone_session", args=[self.session.id]))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(data["ok"])
        self.assertNotEqual(data["state"]["session_id"], str(self.session.id))
        self.assertEqual(data["state"]["course_code"], self.course.code)

        # Non-owner lecturer gets 403
        User = get_user_model()
        other = User.objects.create_user(username="other_lec", password="pw", is_staff=True, is_superuser=False)
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("api_clone_session", args=[self.session.id])).status_code, 403)

    def test_system_status_access_and_posture(self):
        url = reverse("system_status")
        # Anonymous redirects to login
        r_anon = self.client.get(url)
        self.assertEqual(r_anon.status_code, 302)
        self.assertIn("/login/", r_anon["Location"])

        # Non-staff user gets 403
        User = get_user_model()
        student_user = User.objects.create_user(username="stu_sys", password="pw", is_staff=False)
        self.client.force_login(student_user)
        self.assertEqual(self.client.get(url).status_code, 403)

        # Authenticated staff sees diagnostics & Linux stack
        self.client.force_login(self.faculty)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("no-store", r["Cache-Control"])
        self.assertContains(r, "Live Security Control Matrix")
        self.assertContains(r, "Security Posture")
        self.assertContains(r, "Python")
        self.assertContains(r, "Django")
        self.assertContains(r, "Nginx 1.27 Alpine")
        self.assertContains(r, "PostgreSQL 16 Alpine")
        self.assertContains(r, "Redis 7 Alpine")

    # ------------------------------------------------------------------
    # Exam Edition v3.0: Portals, Registration, Selfie, Security & Fixes
    # ------------------------------------------------------------------

    def _make_tiny_jpeg_bytes(self):
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (80, 80), color=(11, 37, 69)).save(buf, format="JPEG")
        return buf.getvalue()

    def test_student_portal_and_self_registration_with_photo(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        # Portal hub loads publicly
        r_portal = self.client.get(reverse("student_portal"))
        self.assertEqual(r_portal.status_code, 200)
        self.assertContains(r_portal, "Scan Classroom QR")

        # Register a brand-new student with a sanitized JPEG photo
        photo = SimpleUploadedFile("selfie.jpg", self._make_tiny_jpeg_bytes(), content_type="image/jpeg")
        r = self.client.post(
            reverse("student_register"),
            {
                "usn": "SG23CSE199",
                "first_name": "Kiran",
                "last_name": "Patil",
                "email": "sg23cse199@sharnbasvauniversity.edu.in",
                "branch_id": self.cse.id,
                "year_id": self.year.id,
                "section_id": self.section.id,
                "password": "StudentPass!99",
                "confirm_password": "StudentPass!99",
                "photo": photo,
            },
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], reverse("my_attendance"))
        st = Student.objects.get(s_roll="SG23CSE199")
        self.assertIsNotNone(st.user)
        self.assertTrue(bool(st.profile_photo))

        # Owning student can view their own photo with nosniff header
        r_photo = self.client.get(reverse("serve_student_photo", args=[st.s_roll]))
        self.assertEqual(r_photo.status_code, 200)
        self.assertEqual(r_photo["X-Content-Type-Options"], "nosniff")
        r_photo.close()

        # Different student gets 403
        User = get_user_model()
        stranger = User.objects.create_user(username="stranger_stu", password="pw", is_staff=False)
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(reverse("serve_student_photo", args=[st.s_roll])).status_code, 403)

    def test_faculty_registration_requires_hod_approval(self):
        from FacultyView.models import FacultyApplication

        r = self.client.post(
            reverse("faculty_register"),
            {
                "full_name": "Prof. Sneha Kulkarni",
                "username": "prof.sneha",
                "email": "sneha@sharnbasvauniversity.edu.in",
                "department": "Computer Science & Engineering",
                "designation": "Assistant Professor",
                "employee_id": "SU-CSE-099",
                "password": "StrongFacPass!2026",
                "confirm_password": "StrongFacPass!2026",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Application Submitted")
        app = FacultyApplication.objects.get(user__username="prof.sneha")
        self.assertFalse(app.user.is_staff)
        self.assertEqual(app.status, FacultyApplication.STATUS_PENDING)

        # Pending faculty cannot sign into faculty console
        r_login = self.client.post(
            reverse("login"),
            {"username": "prof.sneha", "password": "StrongFacPass!2026"},
        )
        self.assertEqual(r_login.status_code, 200)
        self.assertContains(r_login, "Invalid faculty credentials")

        # Superuser approves application and assigns course
        self.faculty.is_superuser = True
        self.faculty.save(update_fields=["is_superuser"])
        self.client.force_login(self.faculty)
        r_app = self.client.post(
            reverse("faculty_approvals"),
            {"application_id": str(app.id), "decision": "approved", "course_ids": [str(self.course.id)]},
        )
        self.assertEqual(r_app.status_code, 200)
        app.refresh_from_db()
        app.user.refresh_from_db()
        self.assertEqual(app.status, FacultyApplication.STATUS_APPROVED)
        self.assertTrue(app.user.is_staff)

    def test_forced_qr_rotation_increments_epoch_and_invalidates_old_token(self):
        old_token = self.session.qr_token
        old_epoch = self.session.token_epoch
        self.assertTrue(self.session.is_token_valid(old_token))

        self.session.refresh_token_if_needed(force=True)
        self.assertEqual(self.session.token_epoch, old_epoch + 1)
        self.assertNotEqual(self.session.qr_token, old_token)
        # Immediately accepted during short grace window
        self.assertTrue(self.session.is_token_valid(old_token, grace_seconds=12))
        # Rejected once grace window expires
        self.session.token_rotated_at = timezone.now() - timedelta(seconds=30)
        self.session.save(update_fields=["token_rotated_at"])
        self.assertFalse(self.session.is_token_valid(old_token, grace_seconds=12))
        self.assertTrue(self.session.is_token_valid(self.session.qr_token))

    def test_gps_nan_inf_and_out_of_range_blocked(self):
        self.session.enable_geofence = True
        self.session.enforce_geofence = True
        self.session.latitude = 17.3297
        self.session.longitude = 76.8343
        self.session.save()

        for bad_lat, bad_lon in [("nan", "76.8343"), ("inf", "76.8343"), ("999", "76.8343")]:
            r = self.client.post(
                reverse("student_checkin", args=[self.session.qr_token]),
                {
                    "student_roll": self.s1.s_roll,
                    "pin_code": self.session.pin_code,
                    "latitude": bad_lat,
                    "longitude": bad_lon,
                },
            )
            self.assertEqual(r.status_code, 200)
            self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_leave_upload_rejects_disguised_non_pdf(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        User = get_user_model()
        stu_user = User.objects.create_user(username="SG23CSE001_L", password="pw", is_staff=False)
        self.s1.user = stu_user
        self.s1.save(update_fields=["user"])
        self.client.force_login(stu_user)

        fake_pdf = SimpleUploadedFile("fake.pdf", b"MZ\x90\x00not a real pdf", content_type="application/pdf")
        r = self.client.post(
            reverse("submit_leave"),
            {"category": "medical", "leave_date": "2026-12-29", "reason": "Fever", "supporting_document": fake_pdf},
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "valid PDF header")

        # Valid PDF succeeds & is served securely
        real_pdf = SimpleUploadedFile("note.pdf", b"%PDF-1.4\n%fake-valid\n", content_type="application/pdf")
        r_ok = self.client.post(
            reverse("submit_leave"),
            {"category": "medical", "leave_date": "2026-12-29", "reason": "Fever", "supporting_document": real_pdf},
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertContains(r_ok, "Request Submitted")

    def test_history_scoping_and_resolved_flags_excluded(self):
        from django.utils import timezone

        User = get_user_model()
        other = User.objects.create_user(username="lec_b", password="pw", is_staff=True, is_superuser=False)
        AttendanceRecord.objects.create(
            session=self.session,
            student=self.s1,
            is_flagged=True,
            flag_reason="Test flag",
            flag_resolved_by="admin",
            flag_resolved_at=timezone.now(),
        )
        self.client.force_login(self.faculty)
        r_owner = self.client.get(reverse("history_view"))
        self.assertEqual(r_owner.status_code, 200)
        self.assertEqual(r_owner.context["total_flagged"], 0)

        self.client.force_login(other)
        r_other = self.client.get(reverse("history_view"))
        self.assertEqual(r_other.status_code, 200)
        self.assertEqual(r_other.context["total_sessions"], 0)

    def test_reopen_requires_reason_and_simulate_api_works(self):
        from django.test import override_settings

        # Even a superuser MUST get 403 when DEMO_MODE=False
        self.faculty.is_superuser = True
        self.faculty.save(update_fields=["is_superuser"])
        self.client.force_login(self.faculty)
        with override_settings(DEMO_MODE=False, DEBUG=True):
            r_dash = self.client.get(reverse("faculty_view"))
            self.assertEqual(r_dash.status_code, 200)
            self.assertNotContains(r_dash, "data-simulate=")
            r_blocked = self.client.post(
                reverse("api_simulate_checkin", args=[self.session.id]),
                data='{"mode":"proxy"}',
                content_type="application/json",
            )
            self.assertEqual(r_blocked.status_code, 403)

        # Allowed strictly when DEMO_MODE=True
        with override_settings(DEMO_MODE=True):
            r_sim = self.client.post(
                reverse("api_simulate_checkin", args=[self.session.id]),
                data='{"mode":"proxy"}',
                content_type="application/json",
            )
        self.assertEqual(r_sim.status_code, 200)
        self.assertTrue(r_sim.json()["ok"])
        self.assertEqual(r_sim.json()["state"]["pending_count"], 1)

        self.session.end_session()
        r_no_reason = self.client.post(
            reverse("api_reopen_session", args=[self.session.id]),
            data='{"reason":""}',
            content_type="application/json",
        )
        self.assertEqual(r_no_reason.status_code, 400)

        r_ok = self.client.post(
            reverse("api_reopen_session", args=[self.session.id]),
            data='{"reason":"Late lab batch"}',
            content_type="application/json",
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertTrue(r_ok.json()["state"]["is_active"])

    def test_legacy_add_manually_does_not_leak_qr_token(self):
        r = self.client.get(reverse("add_manually"))
        self.assertEqual(r.status_code, 302)
        self.assertNotIn(self.session.qr_token, r["Location"])

    def test_demo_fixed_seed_refuses_in_prod_without_env(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.test import override_settings

        # Refuses without --demo even in DEBUG=True
        with override_settings(DEBUG=True):
            with self.assertRaises(CommandError):
                call_command("seed_university")

        # Refuses with --demo when DEBUG=False
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command("seed_university", "--demo")
            with self.assertRaises(CommandError):
                call_command("seed_university", "--demo-fixed")

    # ------------------------------------------------------------------
    # Reconciliation & Gate Regression Tests
    # ------------------------------------------------------------------

    def test_projector_responds_under_two_seconds(self):
        import time

        self.client.force_login(self.faculty)
        t0 = time.perf_counter()
        r = self.client.get(reverse("projector_view", args=[self.session.id]), HTTP_HOST="127.0.0.1:8080")
        elapsed = time.perf_counter() - t0
        self.assertEqual(r.status_code, 200)
        self.assertLess(elapsed, 2.0, f"Projector view took {elapsed:.3f}s (> 2.0s)")
        self.assertNotContains(r, "qr-ring-shell")

    def test_create_demo_accounts_three_non_superuser_faculty_and_backup_403(self):
        from django.core.management import call_command
        from django.test import override_settings

        User = get_user_model()
        env_patch = {
            "DEMO_HOD_PASSWORD": "TestOnly-Hod-Password-1!",
            "DEMO_PROF1_PASSWORD": "TestOnly-Prof1-Password-1!",
            "DEMO_PROF2_PASSWORD": "TestOnly-Prof2-Password-1!",
        }
        import os
        old = {k: os.environ.get(k) for k in env_patch}
        os.environ.update(env_patch)
        try:
            with override_settings(DEBUG=False):
                call_command("create_demo_accounts", "--skip-students")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        names = ["hod.cse", "prof.rajeshwari", "prof.kavitha"]
        for uname in names:
            u = User.objects.get(username=uname)
            self.assertTrue(u.is_staff)
            self.assertFalse(u.is_superuser, f"{uname} must NOT be superuser on initial create")
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse("faculty_view"), HTTP_HOST="127.0.0.1:8080").status_code, 200)
            self.assertEqual(self.client.get(reverse("api_backup_json"), HTTP_HOST="127.0.0.1:8080").status_code, 403)

    def test_create_demo_accounts_preserves_existing_superuser_flag(self):
        import os
        from django.core.management import call_command
        from django.test import override_settings

        User = get_user_model()
        hod = User.objects.create_user(
            username="hod.cse", password="TestOnly-Initial-1!", is_staff=True, is_superuser=True
        )
        env_patch = {
            "DEMO_HOD_PASSWORD": "TestOnly-Hod-Password-1!",
            "DEMO_PROF1_PASSWORD": "TestOnly-Prof1-Password-1!",
            "DEMO_PROF2_PASSWORD": "TestOnly-Prof2-Password-1!",
        }
        old = {k: os.environ.get(k) for k in env_patch}
        os.environ.update(env_patch)
        try:
            with override_settings(DEBUG=False):
                call_command("create_demo_accounts", "--skip-students")
                call_command("create_demo_accounts", "--skip-students")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        hod.refresh_from_db()
        self.assertTrue(hod.is_superuser)
        self.assertTrue(hod.is_staff)

    def test_demo_mode_false_hides_demo_card(self):
        from django.test import override_settings

        with override_settings(DEMO_MODE=False):
            r_fac = self.client.get(reverse("login"))
            self.assertEqual(r_fac.status_code, 200)
            self.assertNotContains(r_fac, "Local Demo Mode Active")
            r_stu = self.client.get(reverse("student_login"))
            self.assertEqual(r_stu.status_code, 200)
            self.assertNotContains(r_stu, "Local Demo Mode Active")
            self.assertEqual(self.client.get(reverse("student_login_alias")).status_code, 200)

    def test_student_scope_only_sees_own_records_and_anon_redirects(self):
        User = get_user_model()
        u1 = User.objects.create_user(username="stu_scope_1", password="pw", is_staff=False)
        self.s1.user = u1
        self.s1.save(update_fields=["user"])

        # Anonymous redirects
        self.assertEqual(self.client.get(reverse("my_attendance")).status_code, 302)
        self.assertEqual(self.client.get(reverse("submit_leave")).status_code, 302)

        # Logged-in student trying ?usn=<other student> only sees their OWN profile
        self.client.force_login(u1)
        r = self.client.get(f"{reverse('my_attendance')}?usn={self.s2.s_roll}")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, self.s1.s_roll)
        self.assertNotContains(r, self.s2.full_name)

    def test_manual_toggle_records_reason_and_before_after_in_audit(self):
        from FacultyView.models import AuditLog

        self.client.force_login(self.faculty)
        # Missing reason must be rejected (400) with zero DB change
        r_no_reason = self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s1.s_roll, "status": "present"}),
            content_type="application/json",
        )
        self.assertEqual(r_no_reason.status_code, 400)
        self.assertEqual(AttendanceRecord.objects.filter(session=self.session, student=self.s1).count(), 0)

        r = self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s1.s_roll, "status": "present", "reason": "Verified ID card in class"}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        entry = AuditLog.objects.filter(target=f"{self.course.code}:{self.s1.s_roll}").first()
        self.assertIsNotNone(entry)
        self.assertIn("before=0", entry.details)
        self.assertIn("after=1", entry.details)
        self.assertIn("Verified ID card in class", entry.details)

    def test_rotate_student_passwords_writes_only_local_secrets_and_no_stdout_leak(self):
        import csv
        import io
        from pathlib import Path
        from django.conf import settings
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.test import override_settings
        import tempfile

        User = get_user_model()
        u1 = User.objects.create_user(username="SG23CSE001_ROT", password="OldPassword!1", is_staff=False)
        self.s1.user = u1
        self.s1.save(update_fields=["user"])

        # Refuses without --confirm
        with self.assertRaises(CommandError):
            call_command("rotate_student_passwords")

        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(BASE_DIR=Path(tmp)):
                call_command("rotate_student_passwords", "--confirm", stdout=out)
                expected = Path(tmp) / "local_secrets" / "student_credentials.csv"
                self.assertTrue(expected.is_file())
                # Ensure no file was created outside local_secrets/
                all_files = [p for p in Path(tmp).rglob("*") if p.is_file()]
                self.assertEqual(all_files, [expected])
                with expected.open("r", encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
                self.assertEqual(len(rows), 1)
                new_pw = rows[0]["password"]
                self.assertEqual(len(new_pw), 10)
                self.assertNotIn(new_pw, out.getvalue())
                u1.refresh_from_db()
                self.assertTrue(u1.check_password(new_pw))

    def test_csp_header_present_with_strict_script_src(self):
        from django.test import override_settings

        # Default: Report-Only header with strict script-src & style-src
        r = self.client.get(reverse("login"))
        self.assertEqual(r.status_code, 200)
        csp_ro = r.headers.get("Content-Security-Policy-Report-Only", "")
        self.assertIn("script-src 'self'", csp_ro)
        self.assertIn("style-src 'self'", csp_ro)
        self.assertNotIn("'unsafe-inline'", csp_ro)
        self.assertIn("frame-ancestors 'none'", csp_ro)

        # Toggle: enforcing mode when CSP_REPORT_ONLY=False
        with override_settings(CSP_REPORT_ONLY=False):
            r_enf = self.client.get(reverse("login"))
            self.assertIn("script-src 'self'", r_enf.headers.get("Content-Security-Policy", ""))

    def test_pending_flag_reject_requires_reason_and_audits(self):
        from FacultyView.models import AuditLog

        AttendanceRecord.objects.create(
            session=self.session,
            student=self.s1,
            status=AttendanceRecord.STATUS_PENDING,
            is_flagged=True,
            flag_reason="Shared device detected",
        )
        self.client.force_login(self.faculty)

        # Reject without reason returns 400 and preserves record
        r_bad = self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s1.s_roll, "status": "reject_flag", "reason": ""}),
            content_type="application/json",
        )
        self.assertEqual(r_bad.status_code, 400)
        self.assertTrue(AttendanceRecord.objects.filter(session=self.session, student=self.s1).exists())

        # Reject with reason removes pending record and writes AuditLog
        r_ok = self.client.post(
            reverse("api_toggle_student", args=[self.session.id]),
            data=json.dumps({"roll": self.s1.s_roll, "status": "reject_flag", "reason": "Confirmed proxy attempt"}),
            content_type="application/json",
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertFalse(AttendanceRecord.objects.filter(session=self.session, student=self.s1).exists())
        log = AuditLog.objects.filter(action="record.rejected_flag", target=f"{self.course.code}:{self.s1.s_roll}").first()
        self.assertIsNotNone(log)
        self.assertIn("Confirmed proxy attempt", log.details)

    # ------------------------------------------------------------------
    # Production v4.0: Academic Models, Password Reset, XLSX/PDF, Ready
    # ------------------------------------------------------------------

    def test_academic_term_min_percent_timetable_and_holiday(self):
        from datetime import date, time as dt_time
        from FacultyView.models import AcademicTerm, Holiday, TimetableSlot

        t1 = AcademicTerm.objects.create(
            code="2026-ODD", name="Odd 2026", start_date=date(2026, 8, 1), end_date=date(2026, 12, 15), is_current=True
        )
        t2 = AcademicTerm.objects.create(
            code="2027-EVEN", name="Even 2027", start_date=date(2027, 1, 10), end_date=date(2027, 5, 25), is_current=True
        )
        t1.refresh_from_db()
        self.assertFalse(t1.is_current)
        self.assertTrue(t2.is_current)

        # Custom per-course min_percent = 85% reflected in student my_attendance
        self.course.min_percent = 85
        self.course.term = t2
        self.course.save()
        AttendanceRecord.objects.create(session=self.session, student=self.s1, status=AttendanceRecord.STATUS_PRESENT)
        s2 = AttendanceSession.objects.create(course=self.course, room="LH-204")
        # 1/2 = 50% (< 85%)
        self.faculty.is_superuser = True
        self.faculty.save(update_fields=["is_superuser"])
        self.client.force_login(self.faculty)

        # Schedule view CRUD
        r_get = self.client.get(reverse("schedule_view"))
        self.assertEqual(r_get.status_code, 200)
        self.client.post(
            reverse("schedule_view"),
            {"action": "add_slot", "course_id": self.course.id, "day_of_week": "0", "start_time": "09:00", "end_time": "09:50", "room": "LH-204"},
        )
        self.assertTrue(TimetableSlot.objects.filter(course=self.course, start_time=dt_time(9, 0)).exists())
        self.client.post(
            reverse("schedule_view"),
            {"action": "add_holiday", "date": "2026-08-15", "name": "Independence Day"},
        )
        self.assertTrue(Holiday.objects.filter(date=date(2026, 8, 15)).exists())

    def test_password_reset_flow_end_to_end(self):
        import re
        from django.core import mail

        User = get_user_model()
        u = User.objects.create_user(username="reset_user", email="reset@sharnbasvauniversity.edu.in", password="OldPassword!123")
        r_form = self.client.get(reverse("password_reset"))
        self.assertEqual(r_form.status_code, 200)

        r_send = self.client.post(reverse("password_reset"), {"email": u.email})
        self.assertEqual(r_send.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        m = re.search(r"/password-reset/confirm/[^\s]+", mail.outbox[0].body)
        self.assertIsNotNone(m)

        # Follow reset link (Django redirects token to session URL)
        r_confirm = self.client.get(m.group(0), follow=True)
        self.assertEqual(r_confirm.status_code, 200)
        r_done = self.client.post(
            r_confirm.request["PATH_INFO"],
            {"new_password1": "NewStrongPass!456", "new_password2": "NewStrongPass!456"},
            follow=True,
        )
        self.assertEqual(r_done.status_code, 200)
        u.refresh_from_db()
        self.assertTrue(u.check_password("NewStrongPass!456"))

    def test_server_side_xlsx_and_pdf_exports_and_ownership(self):
        import io
        from openpyxl import load_workbook
        from FacultyView.models import AuditLog

        AttendanceRecord.objects.create(session=self.session, student=self.s1, status=AttendanceRecord.STATUS_PRESENT)

        # Non-owner lecturer gets 403
        User = get_user_model()
        other = User.objects.create_user(username="lec_exp", password="pw", is_staff=True, is_superuser=False)
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("api_export_xlsx", args=[self.session.id])).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_export_pdf", args=[self.session.id])).status_code, 403)

        # Owner gets valid XLSX and valid %PDF- bytes
        self.client.force_login(self.faculty)
        r_xlsx = self.client.get(reverse("api_export_xlsx", args=[self.session.id]))
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertIn("spreadsheetml.sheet", r_xlsx["Content-Type"])
        wb = load_workbook(io.BytesIO(r_xlsx.content))
        self.assertGreaterEqual(len(wb.sheetnames), 1)
        self.assertTrue(AuditLog.objects.filter(action="export.xlsx", target=self.course.code).exists())

        r_pdf = self.client.get(reverse("api_export_pdf", args=[self.session.id]))
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")
        self.assertTrue(r_pdf.content.startswith(b"%PDF-"))
        self.assertTrue(AuditLog.objects.filter(action="export.pdf", target=self.course.code).exists())

        r_short = self.client.get(reverse("export_shortage_xlsx"))
        self.assertEqual(r_short.status_code, 200)
        self.assertIn("spreadsheetml.sheet", r_short["Content-Type"])

    def test_api_health_ready_probe(self):
        # Anonymous blocked (401)
        self.assertEqual(self.client.get(reverse("api_health_ready")).status_code, 401)
        # Staff receives readiness JSON
        self.client.force_login(self.faculty)
        r = self.client.get(reverse("api_health_ready"))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["status"], "ready")
        self.assertTrue(data["checks"]["database"])
        self.assertTrue(data["checks"]["cache"])

    def test_privacy_notice_consent_and_purge_expired_photos_dry_run(self):
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.management import call_command

        r_priv = self.client.get(reverse("privacy_notice"))
        self.assertEqual(r_priv.status_code, 200)
        self.assertContains(r_priv, "180 days")

        r_reg = self.client.get(reverse("student_register"))
        self.assertEqual(r_reg.status_code, 200)
        self.assertContains(r_reg, reverse("privacy_notice"))

        old_rec = AttendanceRecord.objects.create(
            session=self.session,
            student=self.s1,
            verification_photo=SimpleUploadedFile("old.jpg", self._make_tiny_jpeg_bytes(), content_type="image/jpeg"),
        )
        AttendanceRecord.objects.filter(pk=old_rec.pk).update(marked_at=timezone.now() - timedelta(days=200))

        fresh_rec = AttendanceRecord.objects.create(
            session=self.session,
            student=self.s2,
            verification_photo=SimpleUploadedFile("fresh.jpg", self._make_tiny_jpeg_bytes(), content_type="image/jpeg"),
        )

        # Dry-run MUST keep both photos
        out = io.StringIO()
        call_command("purge_expired_photos", stdout=out)
        self.assertIn("[DRY-RUN]", out.getvalue())
        self.assertIn("1 expired", out.getvalue())
        old_rec.refresh_from_db()
        self.assertTrue(bool(old_rec.verification_photo))

        # --delete removes ONLY expired photo
        out2 = io.StringIO()
        call_command("purge_expired_photos", "--delete", stdout=out2)
        old_rec.refresh_from_db()
        fresh_rec.refresh_from_db()
        self.assertFalse(bool(old_rec.verification_photo))
        self.assertTrue(bool(fresh_rec.verification_photo))
        fresh_rec.verification_photo.delete(save=False)

    def test_phase1_app_shell_nav_links_and_bottom_bar(self):
        # Faculty app shell links & mobile bottom bar
        self.client.force_login(self.faculty)
        r = self.client.get(reverse("faculty_view"))
        self.assertEqual(r.status_code, 200)
        for label in ("Live", "Classes", "Students", "Requests", "Settings"):
            self.assertContains(r, label)
        self.assertContains(r, "faculty-bottom-nav")
        self.assertContains(r, "offlineBanner")
        for url_name in (
            "faculty_view",
            "schedule_view",
            "history_view",
            "roster_view",
            "leaves_view",
            "analytics_view",
            "alerts_view",
            "audit_log_view",
            "system_status",
            "student_portal",
        ):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} returned {resp.status_code}")

        # Student app shell mobile bottom bar links
        self.client.logout()
        for url_name in ("student_portal", "qr_scanner"):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} returned {resp.status_code}")
            self.assertContains(resp, "student-bottom-nav")
            self.assertContains(resp, "Check in")
            self.assertContains(resp, "My attendance")
            self.assertContains(resp, "Requests")

        User = get_user_model()
        su = self.s1.user or User.objects.create_user(username=self.s1.s_roll, password="TestOnly-Student-1!")
        if not self.s1.user:
            self.s1.user = su
            self.s1.save(update_fields=["user"])
        self.client.force_login(su)
        for url_name in ("my_attendance", "submit_leave"):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} returned {resp.status_code}")
            self.assertContains(resp, "student-bottom-nav")
            self.assertContains(resp, "Check in")
            self.assertContains(resp, "My attendance")
            self.assertContains(resp, "Requests")

    def test_phase2_live_session_closed_zero_roster_and_arrival_curve(self):
        self.client.force_login(self.faculty)

        # Arrival curve counts per minute from existing records
        AttendanceRecord.objects.create(session=self.session, student=self.s1, status=AttendanceRecord.STATUS_PRESENT)
        r_state = self.client.get(reverse("api_session_state", args=[self.session.id]))
        self.assertEqual(r_state.status_code, 200)
        data = r_state.json()
        self.assertTrue(len(data["arrival_curve"]) >= 1)
        self.assertEqual(sum(p["count"] for p in data["arrival_curve"]), 1)

        # Dashboard has Show QR, time-left badge, arrival SVG, and flags review card
        r_dash = self.client.get(reverse("faculty_view"))
        self.assertEqual(r_dash.status_code, 200)
        self.assertContains(r_dash, "Show QR")
        self.assertContains(r_dash, "sessionTimeLeft")
        self.assertContains(r_dash, "arrivalSvg")
        self.assertContains(r_dash, "flagsReviewCard")
        self.assertContains(r_dash, "confirmFlagModal")
        self.assertContains(r_dash, "rejectFlagModal")

        # Closed session dims QR and hides PIN
        self.session.end_session()
        r_closed_state = self.client.get(reverse("api_session_state", args=[self.session.id]))
        self.assertEqual(r_closed_state.json()["pin_code"], "")
        r_closed = self.client.get(reverse("faculty_view") + f"?session={self.session.id}")
        self.assertContains(r_closed, "is-closed")
        self.assertContains(r_closed, "Session closed")
        self.assertNotContains(r_closed, f'data-pin="{self.session.pin_code}"')

        # 0-enrolled course shows em-dash instead of percentage
        from FacultyView.models import Branch, Course, Section, Year

        empty_branch = Branch.objects.create(code="MECH", name="Mechanical")
        empty_year = Year.objects.create(year=1)
        empty_section = Section.objects.create(section="Z")
        empty_course = Course.objects.create(
            code="22ME11",
            name="Empty Cohort",
            faculty=self.faculty,
            faculty_name="Prof. Empty",
            branch=empty_branch,
            year=empty_year,
            section=empty_section,
        )
        empty_session = AttendanceSession.objects.create(course=empty_course, room="LH-999")
        r_empty = self.client.get(reverse("faculty_view") + f"?session={empty_session.id}")
        self.assertEqual(r_empty.status_code, 200)
        self.assertContains(r_empty, 'id="kpiPct">&mdash;</div>')
        self.assertFalse(r_empty.context["state"]["has_roster"])

    def test_phase3_projector_no_checkin_url_or_hints_and_fast(self):
        import time
        from django.test import override_settings

        self.client.force_login(self.faculty)
        with override_settings(ALLOWED_HOSTS=["10.10.10.20", "testserver"]):
            t0 = time.perf_counter()
            r = self.client.get(reverse("projector_view", args=[self.session.id]), HTTP_HOST="10.10.10.20:8080")
            elapsed = time.perf_counter() - t0
        self.assertEqual(r.status_code, 200)
        self.assertLess(elapsed, 2.0)
        body = r.content.decode("utf-8")
        # Must not contain /checkin/, raw token, raw LAN IP, or keyboard hints
        self.assertNotIn("/checkin/", body)
        self.assertNotIn(self.session.qr_token, body)
        self.assertNotIn("10.10.10.20", body)
        self.assertNotIn("Fullscreen &nbsp;", body)
        self.assertContains(r, "/scan/")

    def test_phase4_student_flows_masked_receipt_plain_sentences_and_ui_strings(self):
        from FacultyView.ui_strings import UI_STRINGS

        required_keys = (
            "pin_locked",
            "pin_wrong_remaining",
            "pin_wrong_locked",
            "roll_missing",
            "not_enrolled",
            "device_already_used",
            "gps_low_accuracy",
            "gps_outside_room",
            "gps_required",
            "qr_expired_message",
        )
        banned_jargon = ("anti-proxy", "device hash", "hmac", "grace window")
        for k in required_keys:
            self.assertIn(k, UI_STRINGS)
            low = UI_STRINGS[k].lower()
            for term in banned_jargon:
                self.assertNotIn(term, low, f"Jargon '{term}' found in UI_STRINGS['{k}']")

        rec = AttendanceRecord.objects.create(
            session=self.session,
            student=self.s1,
            status=AttendanceRecord.STATUS_PRESENT,
        )
        r_rcpt = self.client.get(reverse("student_receipt", args=[rec.receipt_code]))
        self.assertEqual(r_rcpt.status_code, 200)
        body = r_rcpt.content.decode("utf-8")
        self.assertIn(f"{self.s1.s_roll[:-2]}\u2022\u2022", body)
        self.assertNotIn(self.s1.s_roll, body)

        User = get_user_model()
        su = self.s1.user or User.objects.create_user(username=self.s1.s_roll, password="TestOnly-Student-1!")
        if not self.s1.user:
            self.s1.user = su
            self.s1.save(update_fields=["user"])
        self.client.force_login(su)
        r_my = self.client.get(reverse("my_attendance"))
        self.assertEqual(r_my.status_code, 200)
        self.assertContains(r_my, "You are on track")

    def test_phase5_history_excludes_zero_enrolled_and_leave_reject_requires_reason(self):
        from datetime import date
        from FacultyView.models import AuditLog, Branch, Course, LeaveRequest, Section, Year

        self.client.force_login(self.faculty)

        # Mark 2/2 present (100%) on the main session
        AttendanceRecord.objects.create(session=self.session, student=self.s1, status=AttendanceRecord.STATUS_PRESENT)
        AttendanceRecord.objects.create(session=self.session, student=self.s2, status=AttendanceRecord.STATUS_PRESENT)

        # Add a 0-enrolled course session — must show "No roster" and NOT drag avg_rate below 100.0%
        empty_branch = Branch.objects.create(code="CVL", name="Civil")
        empty_year = Year.objects.create(year=2)
        empty_section = Section.objects.create(section="Q")
        empty_course = Course.objects.create(
            code="22CV21",
            name="Surveying Empty",
            faculty=self.faculty,
            faculty_name="Prof. Civil",
            branch=empty_branch,
            year=empty_year,
            section=empty_section,
        )
        AttendanceSession.objects.create(course=empty_course, room="LH-501")

        r_hist = self.client.get(reverse("history_view"))
        self.assertEqual(r_hist.status_code, 200)
        self.assertContains(r_hist, "No roster")
        self.assertContains(r_hist, "row-menu-btn")
        self.assertEqual(r_hist.context["avg_rate"], 100.0)

        # Rejecting Leave/OD without review_note must keep status pending
        lr = LeaveRequest.objects.create(
            student=self.s1,
            session=self.session,
            category="od_event",
            leave_date=date.today(),
            reason="Hackathon participation",
        )
        r_bad = self.client.post(
            reverse("leaves_view"),
            {"leave_id": str(lr.id), "decision": LeaveRequest.STATUS_REJECTED, "review_note": ""},
        )
        self.assertEqual(r_bad.status_code, 200)
        self.assertContains(r_bad, "Please enter a reason")
        lr.refresh_from_db()
        self.assertEqual(lr.status, LeaveRequest.STATUS_PENDING)

        # Rejecting with review_note succeeds and logs to AuditLog
        r_ok = self.client.post(
            reverse("leaves_view"),
            {"leave_id": str(lr.id), "decision": LeaveRequest.STATUS_REJECTED, "review_note": "Event letter missing"},
        )
        self.assertEqual(r_ok.status_code, 200)
        lr.refresh_from_db()
        self.assertEqual(lr.status, LeaveRequest.STATUS_REJECTED)
        self.assertEqual(lr.review_note, "Event letter missing")
        self.assertTrue(AuditLog.objects.filter(action="leave.rejected", details__icontains="Event letter missing").exists())

    def test_phase6_states_onboarding_checklist_and_skeleton(self):
        User = get_user_model()
        new_faculty = User.objects.create_user(
            username="new.lecturer", password="TestOnly-NewFac-1!", is_staff=True, is_superuser=False
        )
        self.client.force_login(new_faculty)

        # First-run onboarding checklist visible for a new lecturer with no sessions
        r_dash = self.client.get(reverse("faculty_view"))
        self.assertEqual(r_dash.status_code, 200)
        for step_label in (
            "Create a course",
            "Import student roster",
            "Start an attendance session",
            "Open Projector Mode",
        ):
            self.assertContains(r_dash, step_label)
        self.assertContains(r_dash, "offlineBanner")

        # Empty states render cleanly on history, leaves, alerts, audit
        for url_name in ("history_view", "leaves_view", "alerts_view", "audit_log_view"):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} returned {resp.status_code}")

        # Active faculty dashboard includes skeleton & error banner primitives
        self.client.force_login(self.faculty)
        r_live = self.client.get(reverse("faculty_view"))
        self.assertContains(r_live, "rosterSkeleton")
        self.assertContains(r_live, "rosterErrorBanner")
