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
            branch=self.cse,
            year=self.year,
            section=self.section,
        )
        self.s1 = Student.objects.create(
            s_roll="SG23CSE001",
            s_fname="Aarav",
            s_lname="Deshmukh",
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
        self.assertEqual(h.json()["status"], "ok")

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
            data=json.dumps({"roll": self.s1.s_roll, "status": "late"}),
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
        # Student submits OD request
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
        self.client.force_login(self.faculty)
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
