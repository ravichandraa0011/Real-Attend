import base64
import hashlib
import hmac
import secrets
import time
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


def generate_qr_token() -> str:
    return secrets.token_urlsafe(12)


def generate_pin(digits: int = 4) -> str:
    if digits == 6:
        return f"{secrets.randbelow(900000) + 100000}"
    return f"{secrets.randbelow(9000) + 1000}"


def make_window_token(session_id, window_index: int, epoch: int = 1) -> str:
    """Stateless HMAC-SHA256 time-window token (URL-safe, 16 chars)."""
    msg = f"{session_id}|{window_index}|{epoch}".encode("utf-8")
    key = settings.SECRET_KEY.encode("utf-8")
    digest = hmac.new(key, msg, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")[:16]


def student_photo_upload_to(instance, filename: str) -> str:
    return f"student_photos/{uuid.uuid4().hex}.jpg"


def faculty_photo_upload_to(instance, filename: str) -> str:
    return f"faculty_photos/{uuid.uuid4().hex}.jpg"


def selfie_photo_upload_to(instance, filename: str) -> str:
    return f"checkin_selfies/{instance.session_id}/{uuid.uuid4().hex}.jpg"


def leave_doc_upload_to(instance, filename: str) -> str:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "bin").lower()
    if ext not in ("pdf", "jpg", "jpeg", "png"):
        ext = "bin"
    return f"leave_docs/{uuid.uuid4().hex}.{ext}"


class Branch(models.Model):
    code = models.CharField(max_length=12, unique=True)
    name = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        verbose_name = "Department / Branch"
        verbose_name_plural = "Departments / Branches"
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class Year(models.Model):
    year = models.IntegerField(
        unique=True,
        validators=[MinValueValidator(1), MaxValueValidator(4)],
    )

    class Meta:
        ordering = ["year"]

    def __str__(self) -> str:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(self.year, "th")
        return f"{self.year}{suffix} Year"


class Section(models.Model):
    section = models.CharField(max_length=4, unique=True)

    class Meta:
        ordering = ["section"]

    def __str__(self) -> str:
        return self.section


class Student(models.Model):
    s_roll = models.CharField("USN / Roll Number", max_length=24, primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="student_profile",
    )
    s_fname = models.CharField("First Name", max_length=40)
    s_lname = models.CharField("Last Name", max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    s_branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="students")
    s_section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="students")
    s_year = models.ForeignKey(Year, on_delete=models.CASCADE, related_name="students")
    profile_photo = models.FileField(upload_to=student_photo_upload_to, null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["s_roll"]

    @property
    def full_name(self) -> str:
        return f"{self.s_fname} {self.s_lname}".strip()

    def __str__(self) -> str:
        return f"{self.full_name} ({self.s_roll})"


class AcademicTerm(models.Model):
    code = models.CharField(max_length=24, unique=True)  # e.g., 2026-ODD
    name = models.CharField(max_length=100)  # e.g., Odd Semester 2026-27
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-start_date"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            AcademicTerm.objects.exclude(pk=self.pk).filter(is_current=True).update(is_current=False)

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=140)
    faculty_name = models.CharField(max_length=100, default="Faculty")
    faculty = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_courses",
    )
    term = models.ForeignKey(
        AcademicTerm,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="courses",
    )
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="courses")
    year = models.ForeignKey(Year, on_delete=models.CASCADE, related_name="courses")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="courses")
    credits = models.PositiveSmallIntegerField(default=3)
    min_percent = models.PositiveSmallIntegerField(default=75)
    excused_counts_as_present = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def eligible_students(self):
        return Student.objects.filter(
            s_branch=self.branch,
            s_year=self.year,
            s_section=self.section,
            is_active=True,
        ).order_by("s_roll")

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class AttendanceSession(models.Model):
    ROTATE_CHOICES = [
        (15, "Every 15 seconds"),
        (20, "Every 20 seconds"),
        (30, "Every 30 seconds"),
        (60, "Every 60 seconds"),
        (0, "Static (no rotation)"),
    ]

    DURATION_CHOICES = [
        (10, "10 minutes"),
        (20, "20 minutes"),
        (50, "50 minutes (1 lecture)"),
        (90, "90 minutes (Lab)"),
        (0, "Manual close only"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sessions")
    room = models.CharField(max_length=40, default="LH-101")
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.CharField(max_length=80, blank=True, default="")

    qr_token = models.CharField(max_length=32, unique=True, default=generate_qr_token)
    previous_qr_token = models.CharField(max_length=32, blank=True, default="")
    token_epoch = models.PositiveIntegerField(default=1)
    token_rotated_at = models.DateTimeField(default=timezone.now)
    rotate_interval_sec = models.PositiveSmallIntegerField(
        default=20,
        choices=ROTATE_CHOICES,
    )

    pin_code = models.CharField(max_length=6, default=generate_pin)
    require_pin = models.BooleanField(default=True)
    require_selfie = models.BooleanField(default=False)
    block_duplicate_device = models.BooleanField(default=True)
    # Optional classroom GPS geofence
    enable_geofence = models.BooleanField(default=False)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    geofence_radius_m = models.PositiveIntegerField(default=100)
    enforce_geofence = models.BooleanField(default=False)  # False = flag, True = block
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.CharField(max_length=80, blank=True, default="")
    notes = models.CharField(max_length=240, blank=True, default="")

    class Meta:
        ordering = ["-started_at"]

    def check_auto_expire(self) -> bool:
        """Automatically close the session once its scheduled window expires."""
        if self.is_active and self.expires_at and timezone.now() >= self.expires_at:
            self.is_active = False
            self.ended_at = self.expires_at
            self.save(update_fields=["is_active", "ended_at"])
            return True
        return False

    def current_window_index(self) -> int:
        if self.rotate_interval_sec == 0:
            return 0
        return int(time.time()) // int(self.rotate_interval_sec)

    def current_hmac_token(self) -> str:
        return make_window_token(self.id, self.current_window_index(), self.token_epoch)

    def refresh_token_if_needed(self, force: bool = False) -> bool:
        if self.check_auto_expire() or not self.is_active:
            return False
        if not force and self.rotate_interval_sec == 0:
            return False
        if force:
            self.previous_qr_token = self.qr_token
            self.token_epoch = (self.token_epoch or 1) + 1
            self.qr_token = (
                self.current_hmac_token() if self.rotate_interval_sec > 0 else generate_qr_token()
            )
            self.token_rotated_at = timezone.now()
            self.save(update_fields=["previous_qr_token", "token_epoch", "qr_token", "token_rotated_at"])
            return True
        expected = self.current_hmac_token()
        if self.qr_token != expected:
            self.previous_qr_token = self.qr_token
            self.qr_token = expected
            self.token_rotated_at = timezone.now()
            self.save(update_fields=["previous_qr_token", "qr_token", "token_rotated_at"])
            return True
        return False

    def regenerate_pin(self) -> str:
        digits = 6 if len(self.pin_code or "") == 6 else 4
        self.pin_code = generate_pin(digits=digits)
        self.save(update_fields=["pin_code"])
        return self.pin_code

    def seconds_until_rotation(self) -> int:
        if not self.is_active or self.rotate_interval_sec == 0:
            return 0
        interval = int(self.rotate_interval_sec)
        return interval - (int(time.time()) % interval)

    def seconds_until_expiry(self) -> int | None:
        if not self.is_active or not self.expires_at:
            return None
        return max(0, int(round((self.expires_at - timezone.now()).total_seconds())))

    def is_token_valid(self, token: str, grace_seconds: int | None = None) -> bool:
        if self.check_auto_expire() or not self.is_active:
            return False
        if grace_seconds is None:
            grace_seconds = getattr(settings, "QR_GRACE_SECONDS", 12)
        epoch = self.token_epoch or 1
        # Stateless HMAC time-window check: current window always valid; previous window during grace
        if self.rotate_interval_sec > 0:
            interval = int(self.rotate_interval_sec)
            now_ts = int(time.time())
            win = now_ts // interval
            elapsed_in_win = now_ts % interval
            if hmac.compare_digest(token, make_window_token(self.id, win, epoch)):
                return True
            if elapsed_in_win <= grace_seconds and hmac.compare_digest(token, make_window_token(self.id, win - 1, epoch)):
                return True
            # Accept previous token strictly during the short grace window after rotation
            if (
                self.previous_qr_token
                and hmac.compare_digest(token, self.previous_qr_token)
                and timezone.now() - self.token_rotated_at <= timedelta(seconds=grace_seconds)
            ):
                return True
            # Accept stored token only during the grace window (never stale infinite replay)
            if (
                hmac.compare_digest(token, self.qr_token)
                and timezone.now() - self.token_rotated_at <= timedelta(seconds=interval + grace_seconds)
            ):
                return True
            return False
        # Static QR (dev only)
        return hmac.compare_digest(token, self.qr_token)

    def end_session(self) -> None:
        self.is_active = False
        self.ended_at = timezone.now()
        self.save(update_fields=["is_active", "ended_at"])

    @property
    def total_eligible(self) -> int:
        return self.course.eligible_students().count()

    @property
    def present_count(self) -> int:
        return self.records.exclude(status=AttendanceRecord.STATUS_PENDING).count()

    @property
    def pending_count(self) -> int:
        return self.records.filter(status=AttendanceRecord.STATUS_PENDING).count()

    @property
    def flagged_count(self) -> int:
        return self.records.filter(is_flagged=True).count()

    @property
    def attendance_percentage(self) -> float:
        total = self.total_eligible
        if total == 0:
            return 0.0
        return round((self.present_count / total) * 100, 1)

    def __str__(self) -> str:
        return f"{self.course.code} ({self.room}) — {self.started_at:%d %b %Y, %H:%M}"


class AttendanceRecord(models.Model):
    METHOD_QR = "qr"
    METHOD_MANUAL = "manual"
    METHOD_CHOICES = [
        (METHOD_QR, "QR Scan"),
        (METHOD_MANUAL, "Manual"),
    ]

    STATUS_PRESENT = "present"
    STATUS_LATE = "late"
    STATUS_EXCUSED = "excused"
    STATUS_PENDING = "pending"
    STATUS_CHOICES = [
        (STATUS_PRESENT, "Present"),
        (STATUS_LATE, "Late"),
        (STATUS_EXCUSED, "Approved OD/Leave"),
        (STATUS_PENDING, "Pending Verification"),
    ]

    receipt_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    session = models.ForeignKey(
        AttendanceSession, on_delete=models.CASCADE, related_name="records"
    )
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="attendance_records"
    )
    marked_at = models.DateTimeField(default=timezone.now, db_index=True)
    method = models.CharField(max_length=12, choices=METHOD_CHOICES, default=METHOD_QR)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_PRESENT)
    marked_by = models.CharField(max_length=80, blank=True, default="qr-self")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    distance_m = models.FloatField(null=True, blank=True)
    gps_accuracy_m = models.FloatField(null=True, blank=True)
    verification_photo = models.FileField(upload_to=selfie_photo_upload_to, null=True, blank=True)
    device_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    cookie_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    is_flagged = models.BooleanField(default=False, db_index=True)
    flag_reason = models.CharField(max_length=180, blank=True, default="")
    flag_resolved_by = models.CharField(max_length=80, blank=True, default="")
    flag_resolution_reason = models.CharField(max_length=240, blank=True, default="")
    flag_resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("session", "student")
        ordering = ["-marked_at"]

    def __str__(self) -> str:
        return f"{self.student.s_roll} — {self.session.course.code} ({self.status})"


class LeaveRequest(models.Model):
    CATEGORY_CHOICES = [
        ("medical", "Medical Leave"),
        ("od_event", "On-Duty (Hackathon / Event)"),
        ("od_sports", "On-Duty (Sports / NSS / NCC)"),
        ("personal", "Personal Emergency"),
    ]
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="leave_requests")
    session = models.ForeignKey(
        AttendanceSession, on_delete=models.SET_NULL, null=True, blank=True, related_name="leave_requests"
    )
    leave_date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="medical")
    reason = models.CharField(max_length=400)
    supporting_document = models.FileField(upload_to=leave_doc_upload_to, null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    reviewed_by = models.CharField(max_length=80, blank=True, default="")
    review_note = models.CharField(max_length=240, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.student.s_roll} — {self.category} ({self.status})"


class ImmutableAuditQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionError("AuditLog entries are immutable and cannot be deleted.")

    async def adelete(self):
        raise PermissionError("AuditLog entries are immutable and cannot be deleted.")

    def update(self, **kwargs):
        raise PermissionError("AuditLog entries are immutable and cannot be modified.")

    async def aupdate(self, **kwargs):
        raise PermissionError("AuditLog entries are immutable and cannot be modified.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise PermissionError("AuditLog entries are immutable and cannot be modified.")

    async def abulk_update(self, objs, fields, batch_size=None):
        raise PermissionError("AuditLog entries are immutable and cannot be modified.")


class AuditLog(models.Model):
    actor = models.CharField(max_length=80, db_index=True)
    action = models.CharField(max_length=60, db_index=True)
    target = models.CharField(max_length=120, blank=True, default="")
    details = models.CharField(max_length=320, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = ImmutableAuditQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise PermissionError("AuditLog entries are append-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog entries are immutable and cannot be deleted.")

    def __str__(self) -> str:
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.actor}: {self.action} ({self.target})"


class FacultyApplication(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending Approval"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="faculty_application",
    )
    full_name = models.CharField(max_length=120)
    employee_id = models.CharField(max_length=32, unique=True)
    email = models.EmailField()
    department = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="faculty_applications")
    designation = models.CharField(max_length=80, default="Assistant Professor")
    profile_photo = models.FileField(upload_to=faculty_photo_upload_to, null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    reviewed_by = models.CharField(max_length=80, blank=True, default="")
    review_note = models.CharField(max_length=240, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.employee_id}) — {self.status}"


class InterventionNote(models.Model):
    CHANNEL_CHOICES = [
        ("meeting", "In-Person Advising"),
        ("call", "Parent / Guardian Call"),
        ("email", "Email Warning"),
        ("sms", "SMS / WhatsApp Notice"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="interventions")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="interventions_authored"
    )
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="meeting")
    note = models.CharField(max_length=400)
    follow_up_date = models.DateField(null=True, blank=True)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.student.s_roll} — {self.get_channel_display()} ({self.created_at:%d %b})"


class TimetableSlot(models.Model):
    DAY_CHOICES = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="timetable_slots")
    day_of_week = models.PositiveSmallIntegerField(choices=DAY_CHOICES, db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=40, default="LH-204")

    class Meta:
        ordering = ["day_of_week", "start_time"]
        unique_together = ("course", "day_of_week", "start_time")

    def __str__(self) -> str:
        return f"{self.course.code} — {self.get_day_of_week_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


class Holiday(models.Model):
    date = models.DateField(unique=True, db_index=True)
    name = models.CharField(max_length=120)
    term = models.ForeignKey(
        AcademicTerm, null=True, blank=True, on_delete=models.SET_NULL, related_name="holidays"
    )
    is_university_wide = models.BooleanField(default=True)

    class Meta:
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.date:%Y-%m-%d} — {self.name}"
