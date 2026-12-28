from django.conf import settings
from django.contrib.auth import authenticate, login
from django.contrib.auth.views import redirect_to_login
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from FacultyView.models import AttendanceRecord, AttendanceSession, Course, LeaveRequest, Student
from FacultyView.utils import (
    attach_device_cookie,
    attendance_recovery_plan,
    build_device_hash,
    clear_login_failures,
    clear_pin_failures,
    get_client_ip,
    get_or_issue_device_cookie,
    hash_value,
    haversine_meters,
    is_login_locked,
    is_pin_locked,
    record_login_failure,
    record_pin_failure,
)


def _find_session_by_token(token: str):
    direct = (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .filter(Q(qr_token=token) | Q(previous_qr_token=token))
        .first()
    )
    if direct:
        return direct
    # Resolve stateless HMAC window tokens even when no faculty tab is polling
    for s in AttendanceSession.objects.select_related(
        "course", "course__branch", "course__year", "course__section"
    ).filter(is_active=True):
        if s.is_token_valid(token):
            return s
    return None


def student_checkin(request, token: str):
    session = _find_session_by_token(token)
    if not session:
        return render(
            request,
            "StudentView/status.html",
            {
                "status_type": "error",
                "title": "Invalid attendance link",
                "message": "This QR code does not match any active session. Scan the latest code shown on the classroom projector.",
            },
            status=404,
        )

    session.check_auto_expire()
    if not session.is_active:
        return render(
            request,
            "StudentView/status.html",
            {
                "status_type": "closed",
                "title": "Session has ended",
                "message": f"Attendance for {session.course.code} — {session.course.name} is now closed. Contact {session.course.faculty_name} for manual assistance.",
            },
        )

    if not session.is_token_valid(token):
        return render(
            request,
            "StudentView/status.html",
            {
                "status_type": "expired",
                "title": "QR code expired",
                "message": "For anti-proxy protection, classroom QR codes rotate automatically. Please scan the fresh code currently displayed on the projector.",
            },
        )

    eligible_qs = session.course.eligible_students()
    all_students = list(eligible_qs)
    marked_rolls = set(session.records.values_list("student_id", flat=True))
    # Unmarked students first so latecomers find their name immediately
    students = [s for s in all_students if s.s_roll not in marked_rolls] + [
        s for s in all_students if s.s_roll in marked_rolls
    ]
    remaining_count = len(all_students) - len(marked_rolls)
    error = ""
    lockout_seconds = 0
    cookie_val, is_new_cookie = get_or_issue_device_cookie(request)
    ip_addr = get_client_ip(request)

    if request.method == "POST":
        roll = request.POST.get("student_roll", "").strip().upper()
        entered_pin = request.POST.get("pin_code", "").strip()
        device_id = request.POST.get("device_id", "").strip()

        lock_id = roll or ip_addr
        locked, lockout_sec = is_pin_locked(session.id, lock_id)
        if locked:
            lockout_seconds = max(1, int(lockout_sec or 1))
            error = f"Too many incorrect PIN attempts. Please wait {lockout_seconds} seconds before trying again."
        elif not roll:
            error = "Please select your name and USN from the list."
        elif session.require_pin and entered_pin != session.pin_code:
            attempts = record_pin_failure(session.id, lock_id)
            remaining = max(0, getattr(settings, "PIN_MAX_ATTEMPTS", 5) - attempts)
            if remaining == 0:
                lockout_seconds = max(1, int(lockout_sec or getattr(settings, "PIN_LOCKOUT_SECONDS", 300)))
                error = f"Maximum PIN attempts reached. Check-in is temporarily locked for {lockout_seconds} seconds."
            else:
                error = f"Incorrect classroom PIN. {remaining} attempt(s) remaining before temporary lockout."
        else:
            clear_pin_failures(session.id, lock_id)
            # Enforce cohort membership so students from another branch/year cannot spoof attendance
            student = eligible_qs.filter(s_roll=roll).first()
            if not student:
                error = "Your USN is not enrolled in this course section."
            else:
                existing = AttendanceRecord.objects.filter(session=session, student=student).first()
                if existing:
                    resp = redirect("student_receipt", receipt_code=existing.receipt_code)
                    if is_new_cookie:
                        attach_device_cookie(resp, cookie_val)
                    return resp

                device_hash = build_device_hash(request, device_id)
                cookie_hash = hash_value(cookie_val)

                # Multi-signal proxy check: localStorage device_id hash OR HttpOnly signed cookie hash
                dup_device = (
                    AttendanceRecord.objects.filter(session=session)
                    .filter(Q(device_hash=device_hash) | Q(cookie_hash=cookie_hash))
                    .exclude(student=student)
                    .first()
                )

                # Secondary soft signal: >N distinct USNs from the same non-loopback IP
                ip_threshold = getattr(settings, "IP_SOFT_FLAG_THRESHOLD", 2)
                same_ip_count = 0
                if ip_addr not in ("127.0.0.1", "::1"):
                    same_ip_count = (
                        AttendanceRecord.objects.filter(session=session, ip_address=ip_addr)
                        .exclude(student=student)
                        .count()
                    )

                # Classroom GPS geofence check (fail-closed when enforcement is on)
                distance_m = None
                gps_accuracy_m = None
                geo_flag = ""
                geo_blocked = False
                max_acc = getattr(settings, "GPS_MAX_ACCURACY_M", 50)
                if session.enable_geofence:
                    if session.latitude is None or session.longitude is None:
                        if session.enforce_geofence:
                            geo_blocked = True
                            error = "Classroom geofence coordinates are not configured. Contact your faculty."
                        else:
                            geo_flag = "Classroom GPS coordinates missing"
                    else:
                        raw_lat = request.POST.get("latitude", "").strip()
                        raw_lon = request.POST.get("longitude", "").strip()
                        raw_acc = request.POST.get("accuracy", "").strip()
                        if raw_lat and raw_lon:
                            try:
                                s_lat, s_lon = float(raw_lat), float(raw_lon)
                                if raw_acc:
                                    gps_accuracy_m = max(0.0, float(raw_acc))
                                distance_m = haversine_meters(session.latitude, session.longitude, s_lat, s_lon)
                                if gps_accuracy_m is not None and gps_accuracy_m > max_acc:
                                    if session.enforce_geofence:
                                        geo_blocked = True
                                        error = f"GPS accuracy too low (±{int(gps_accuracy_m)}m > {max_acc}m). Move near a window or retry."
                                    else:
                                        geo_flag = f"Low GPS accuracy (±{int(gps_accuracy_m)}m)"
                                else:
                                    effective_radius = session.geofence_radius_m + (gps_accuracy_m or 0.0)
                                    if distance_m > effective_radius:
                                        if session.enforce_geofence:
                                            geo_blocked = True
                                            error = f"You are {int(distance_m)}m away from the classroom (allowed: {int(effective_radius)}m)."
                                        else:
                                            geo_flag = f"Outside classroom radius ({int(distance_m)}m > {int(effective_radius)}m)"
                            except ValueError:
                                if session.enforce_geofence:
                                    geo_blocked = True
                                    error = "Invalid GPS coordinates submitted."
                                else:
                                    geo_flag = "Invalid GPS coordinates submitted"
                        else:
                            if session.enforce_geofence:
                                geo_blocked = True
                                error = "Location verification is required for this class. Please allow GPS access and retry."
                            else:
                                geo_flag = "GPS location not provided"

                if geo_blocked:
                    pass
                elif dup_device and session.block_duplicate_device:
                    error = "This device has already been used to mark attendance in this session. Contact your faculty if you share a device."
                else:
                    reasons = []
                    if dup_device:
                        reasons.append(f"Shared device/browser also marked {dup_device.student_id}")
                    elif same_ip_count >= ip_threshold:
                        reasons.append(f"Same IP used by {same_ip_count + 1} students in this session")
                    if geo_flag:
                        reasons.append(geo_flag)

                    is_flagged = bool(reasons)
                    flag_reason = "; ".join(reasons)

                    late_mins = getattr(settings, "LATE_THRESHOLD_MINUTES", 15)
                    minutes_since_start = (timezone.now() - session.started_at).total_seconds() / 60
                    if is_flagged:
                        # Flagged records stay pending until faculty confirms
                        status = AttendanceRecord.STATUS_PENDING
                    else:
                        status = (
                            AttendanceRecord.STATUS_LATE
                            if minutes_since_start > late_mins
                            else AttendanceRecord.STATUS_PRESENT
                        )

                    try:
                        with transaction.atomic():
                            record = AttendanceRecord.objects.create(
                                session=session,
                                student=student,
                                method=AttendanceRecord.METHOD_QR,
                                status=status,
                                marked_by="qr-self",
                                ip_address=ip_addr,
                                distance_m=distance_m,
                                gps_accuracy_m=gps_accuracy_m,
                                device_hash=device_hash,
                                cookie_hash=cookie_hash,
                                is_flagged=is_flagged,
                                flag_reason=flag_reason,
                            )
                    except IntegrityError:
                        # Handle simultaneous double-tap cleanly without a 500 error
                        record = AttendanceRecord.objects.get(session=session, student=student)

                    resp = redirect("student_receipt", receipt_code=record.receipt_code)
                    if is_new_cookie:
                        attach_device_cookie(resp, cookie_val)
                    return resp

    resp = render(
        request,
        "StudentView/checkin.html",
        {
            "session": session,
            "students": students,
            "marked_rolls": marked_rolls,
            "marked_count": len(marked_rolls),
            "remaining_count": remaining_count,
            "error": error,
            "lockout_seconds": lockout_seconds,
            "gps_max_accuracy_m": getattr(settings, "GPS_MAX_ACCURACY_M", 50),
            "token": token,
        },
    )
    if is_new_cookie:
        attach_device_cookie(resp, cookie_val)
    return resp


def student_receipt(request, receipt_code):
    record = get_object_or_404(
        AttendanceRecord.objects.select_related(
            "student", "student__s_branch", "session", "session__course"
        ),
        receipt_code=receipt_code,
    )
    response = render(
        request,
        "StudentView/receipt.html",
        {
            "record": record,
            "session": record.session,
            "student": record.student,
        },
    )
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def student_login_view(request):
    """Student authentication portal using linked USN account."""
    if request.user.is_authenticated:
        return redirect("my_attendance")
    error = ""
    next_url = request.GET.get("next") or request.POST.get("next") or ""
    ip_addr = get_client_ip(request)
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        locked, lockout_sec = is_login_locked(username, ip_addr)
        if locked:
            error = f"Too many failed login attempts. Try again in {lockout_sec} seconds."
        else:
            user = authenticate(request, username=username, password=password)
            if user is not None and user.is_active:
                clear_login_failures(username, ip_addr)
                login(request, user)
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect("my_attendance")
            record_login_failure(username, ip_addr)
            error = "Invalid USN or password."
    return render(request, "StudentView/student_login.html", {"error": error, "next": next_url})


def my_attendance(request):
    """Authenticated student self-service lookup (staff may query any USN; students see only their own)."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), "/student-login/")

    student = None
    subject_rows = []
    overall_pct = 0.0
    total_held = 0
    total_attended = 0
    error = ""

    if request.user.is_staff:
        usn = request.GET.get("usn", "").strip().upper()
        if usn:
            student = Student.objects.select_related("s_branch", "s_year", "s_section").filter(
                s_roll=usn, is_active=True
            ).first()
            if not student:
                error = f"No active student record found for USN {usn}."
    else:
        student = getattr(request.user, "student_profile", None)
        usn = student.s_roll if student else ""
        if not student:
            error = "Your account is not linked to an active student profile."

    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    if student:
        courses = Course.objects.filter(
            branch=student.s_branch,
            year=student.s_year,
            section=student.s_section,
        ).order_by("code")
        for c in courses:
            held = AttendanceSession.objects.filter(course=c, is_deleted=False).count()
            rec_qs = AttendanceRecord.objects.filter(
                session__course=c, session__is_deleted=False, student=student
            ).exclude(status=AttendanceRecord.STATUS_PENDING)
            if not c.excused_counts_as_present:
                rec_qs = rec_qs.exclude(status=AttendanceRecord.STATUS_EXCUSED)
            attended = rec_qs.count()
            plan = attendance_recovery_plan(attended, held, threshold)
            total_held += held
            total_attended += attended
            step_count = min(12, plan["classes_needed"])
            subject_rows.append({
                "course": c,
                "held": held,
                "attended": attended,
                "recovery_steps": list(range(1, step_count + 1)),
                "recovery_overflow": max(0, plan["classes_needed"] - step_count),
                **plan,
            })
        overall = attendance_recovery_plan(total_attended, total_held, threshold)
        overall_pct = overall["percentage"]
        overall_plan = overall
        overall_step_count = min(12, overall["classes_needed"])
        overall_steps = list(range(1, overall_step_count + 1))
        overall_overflow = max(0, overall["classes_needed"] - overall_step_count)
    else:
        overall_plan = {"percentage": 0.0, "is_shortage": False, "classes_needed": 0, "safe_to_miss": 0}
        overall_steps = []
        overall_overflow = 0

    return render(
        request,
        "StudentView/my_attendance.html",
        {
            "usn": usn,
            "student": student,
            "subject_rows": subject_rows,
            "total_held": total_held,
            "total_attended": total_attended,
            "overall_pct": overall_pct,
            "overall_plan": overall_plan,
            "overall_steps": overall_steps,
            "overall_overflow": overall_overflow,
            "error": error,
        },
    )


def qr_scanner_view(request):
    """In-browser PWA camera QR scanner using native BarcodeDetector API."""
    return render(request, "StudentView/scanner.html")


def submit_leave_view(request):
    """Authenticated Student Leave / On-Duty (OD) request portal."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), "/student-login/")

    notice = ""
    error = ""
    reference_id = ""
    submitted_leave = None
    if request.method == "POST":
        if request.user.is_staff:
            usn = request.POST.get("usn", "").strip().upper()
            student = Student.objects.filter(s_roll=usn, is_active=True).first()
        else:
            student = getattr(request.user, "student_profile", None)
            usn = student.s_roll if student else ""

        category = request.POST.get("category", "medical")
        leave_date = request.POST.get("leave_date") or str(timezone.localdate())
        reason = request.POST.get("reason", "").strip()[:400]
        session_id = request.POST.get("session_id", "").strip()
        doc = request.FILES.get("supporting_document")

        if not student:
            error = f"No active student profile found for {usn or request.user.username}."
        elif not reason:
            error = "Please provide a short reason for your request."
        elif category == "medical" and not doc:
            error = "Medical leave requests require a supporting document upload (PDF/JPG/PNG)."
        elif doc and doc.size > 5 * 1024 * 1024:
            error = "Supporting document must be smaller than 5 MB."
        else:
            session_obj = AttendanceSession.objects.filter(id=session_id).first() if session_id else None
            lr = LeaveRequest.objects.create(
                student=student,
                session=session_obj,
                leave_date=leave_date,
                category=category,
                reason=reason,
                supporting_document=doc,
            )
            reference_id = f"LV-{str(lr.id).split('-')[0].upper()}"
            submitted_leave = {
                "reference_id": reference_id,
                "usn": student.s_roll,
                "category": lr.get_category_display(),
                "leave_date": str(leave_date),
                "session_label": f"{session_obj.course.code} ({session_obj.room})" if session_obj else "General (entire day)",
            }
            notice = f"Leave/OD request submitted for {student.s_roll}. Reference ID: {reference_id}."

    recent_sessions = AttendanceSession.objects.select_related("course").filter(is_deleted=False).order_by("-started_at")[:15]
    return render(
        request,
        "StudentView/leave_submit.html",
        {
            "categories": LeaveRequest.CATEGORY_CHOICES,
            "recent_sessions": recent_sessions,
            "today": str(timezone.localdate()),
            "notice": notice,
            "error": error,
            "reference_id": reference_id,
            "submitted_leave": submitted_leave,
        },
    )


def add_manually_post(request):
    if request.method == "POST":
        active = AttendanceSession.objects.filter(is_active=True).first()
        if active and not active.check_auto_expire():
            return redirect("student_checkin", token=active.qr_token)
    return redirect("faculty_view")


def submitted(request):
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "success",
            "title": "Attendance recorded",
            "message": "Your attendance has been saved to Sharnbasva University records. You may close this page.",
        },
    )
