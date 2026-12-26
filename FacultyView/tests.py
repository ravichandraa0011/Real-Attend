from django.test import TestCase
from django.urls import reverse

from FacultyView.models import AttendanceRecord, AttendanceSession, Branch, Course, Section, Student, Year


class AttendancePlatformTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(code="CSE", name="Computer Science & Engineering")
        self.year = Year.objects.create(year=3)
        self.section = Section.objects.create(section="A")
        self.course = Course.objects.create(
            code="22CS51",
            name="Database Management Systems",
            faculty_name="Dr. Shivakumar M.",
            branch=self.branch,
            year=self.year,
            section=self.section,
        )
        self.s1 = Student.objects.create(
            s_roll="3SU22CS001",
            s_fname="Aarav",
            s_lname="Deshmukh",
            s_branch=self.branch,
            s_year=self.year,
            s_section=self.section,
        )
        self.s2 = Student.objects.create(
            s_roll="3SU22CS002",
            s_fname="Ananya",
            s_lname="Kulkarni",
            s_branch=self.branch,
            s_year=self.year,
            s_section=self.section,
        )
        self.session = AttendanceSession.objects.create(
            course=self.course,
            room="LH-204",
            require_pin=True,
            pin_code="4321",
        )

    def test_pages_render_ok(self):
        for url in [
            reverse("faculty_view"),
            reverse("history_view"),
            reverse("roster_view"),
            reverse("projector_view", args=[self.session.id]),
            reverse("session_report", args=[self.session.id]),
            reverse("student_checkin", args=[self.session.qr_token]),
        ]:
            resp = self.client.get(url, HTTP_HOST="127.0.0.1:8080")
            self.assertEqual(resp.status_code, 200, f"Failed for {url}")

    def test_token_rotation_keeps_grace_window(self):
        old_token = self.session.qr_token
        rotated = self.session.refresh_token_if_needed(force=True)
        self.assertTrue(rotated)
        self.assertNotEqual(old_token, self.session.qr_token)
        self.assertTrue(self.session.is_token_valid(self.session.qr_token))
        self.assertTrue(self.session.is_token_valid(old_token, grace_seconds=12))
        self.assertFalse(self.session.is_token_valid("invalid-token"))

    def test_pin_required_and_proxy_flag(self):
        url = reverse("student_checkin", args=[self.session.qr_token])
        # Wrong PIN
        resp = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "0000", "device_id": "phone-a"})
        self.assertContains(resp, "Incorrect classroom PIN")
        self.assertEqual(AttendanceRecord.objects.count(), 0)

        # Valid first check-in
        resp = self.client.post(url, {"student_roll": self.s1.s_roll, "pin_code": "4321", "device_id": "phone-a"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

        # Second student from same device gets flagged
        resp = self.client.post(url, {"student_roll": self.s2.s_roll, "pin_code": "4321", "device_id": "phone-a"})
        self.assertEqual(resp.status_code, 302)
        rec2 = AttendanceRecord.objects.get(student=self.s2)
        self.assertTrue(rec2.is_flagged)

    def test_csv_export_contains_sharnbasva_header(self):
        AttendanceRecord.objects.create(session=self.session, student=self.s1, method="qr")
        resp = self.client.get(reverse("api_export_csv", args=[self.session.id]))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8-sig")
        self.assertIn("Sharnbasva University", body)
        self.assertIn("3SU22CS001", body)
