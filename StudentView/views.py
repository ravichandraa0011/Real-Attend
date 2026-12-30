import math
import re
from datetime import date

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.views import redirect_to_login
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from FacultyView.models import (
    AttendanceRecord,
    AttendanceSession,
    Branch,
    Course,
    LeaveRequest,
    Section,
    Student,
    Year,
)
from FacultyView.ui_strings import UI_STRINGS
from FacultyView.utils import (
    attach_device_cookie,
    attendance_recovery_plan,
    build_device_hash,
    clear_login_failures,
    clear_pin_failures,
    decode_data_url_photo,
    get_client_ip,
    get_or_issue_device_cookie,
    hash_value,
    haversine_meters,
    is_login_locked,
    is_pin_locked,
    log_audit,
    record_login_failure,
    record_pin_failure,
    sanitize_image_file,
    validate_leave_upload,
)

USN_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,23}$")


def _find_session_by_token(token: str):
    direct = (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .filter(Q(qr_token=token) | Q(previous_qr_token=token), is_deleted=False)
        .first()
    )
    if direct:
        return direct
    for s in AttendanceSession.objects.select_related(
        "course", "course__branch", "course__year", "course__section"
    ).filter(is_active=True, is_deleted=False):
        if s.is_token_valid(token):
            return s
    return None


def privacy_notice_view(request):
    """Public privacy & photo retention notice linked from registration and selfie capture."""
    return render(
        request,
        "StudentView/privacy.html",
        {"retention_days": int(getattr(settings, "PHOTO_RETENTION_DAYS", 180))},
    )


def student_portal_view(request):
    """Dedicated Student Portal Hub explaining QR check-in, registration, login, and Leave/OD."""
    student = getattr(request.user, "student_profile", None) if request.user.is_authenticated else None
    active_sessions = []
    if student:
        active_sessions = list(
            AttendanceSession.objects.select_related("course")
            .filter(
                is_active=True,
                is_deleted=False,
                course__branch=student.s_branch,
                course__year=student.s_year,
                course__section=student.s_section,
            )
            .order_by("-started_at")[:3]
        )
    return render(
        request,
        "StudentView/portal.html",
        {
            "student": student,
            "active_sessions": active_sessions,
            "demo_mode": bool(getattr(settings, "DEMO_MODE", False)),
            "total_students": Student.objects.filter(is_active=True).count(),
        },
    )


def student_register_view(request):
    """Self-service student registration with free live photo / selfie capture."""
    if request.user.is_authenticated and not request.user.is_staff:
        return redirect("my_attendance")

    error = ""
    form = {
        "usn": "",
        "first_name": "",
        "last_name": "",
        "email": "",
        "branch_id": "",
        "year_id": "",
        "section_id": "",
    }
    branches = Branch.objects.all().order_by("code")
    years = Year.objects.all().order_by("year")
    sections = Section.objects.all().order_by("section")

    if request.method == "POST":
        usn = request.POST.get("usn", "").strip().upper()
        first_name = request.POST.get("first_name", "").strip()[:40]
        last_name = request.POST.get("last_name", "").strip()[:40]
        email = request.POST.get("email", "").strip().lower()[:120]
        branch_id = request.POST.get("branch_id", "").strip()
        year_id = request.POST.get("year_id", "").strip()
        section_id = request.POST.get("section_id", "").strip()
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")
        selfie_data = request.POST.get("selfie_data", "").strip()
        photo_file = request.FILES.get("photo")

        form = {
            "usn": usn,
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "branch_id": branch_id,
            "year_id": year_id,
            "section_id": section_id,
        }

        User = get_user_model()
        existing_student = Student.objects.filter(s_roll=usn).first() if usn else None

        if not USN_RE.match(usn):
            error = "Enter a valid USN (3–24 uppercase letters/numbers, e.g., SG23CSE181)."
        elif existing_student and existing_student.user_id is not None:
            error = f"{usn} is already registered. Please sign in with your password instead."
        elif not existing_student and not (first_name and branch_id and year_id and section_id):
            error = "Please enter your name, branch, year, and section."
        elif len(password) < 6:
            error = "Password must be at least 6 characters long."
        elif password != confirm:
            error = "Passwords do not match."
        elif User.objects.filter(username__iexact=usn).exists():
            error = f"An account for {usn} already exists. Please sign in instead."
        else:
            cleaned_photo = None
            try:
                if selfie_data:
                    cleaned_photo = decode_data_url_photo(selfie_data)
                elif photo_file:
                    cleaned_photo = sanitize_image_file(photo_file)
            except ValueError as exc:
                error = str(exc)

            if not error:
                try:
                    with transaction.atomic():
                        if existing_student:
                            student = existing_student
                            if first_name:
                                student.s_fname = first_name
                            if last_name:
                                student.s_lname = last_name
                            if email and "@" in email:
                                student.email = email
                        else:
                            student = Student(
                                s_roll=usn,
                                s_fname=first_name,
                                s_lname=last_name,
                                email=email or f"{usn.lower()}@sharnbasvauniversity.edu.in",
                                s_branch_id=branch_id,
                                s_year_id=year_id,
                                s_section_id=section_id,
                                is_active=True,
                            )
                        user = User.objects.create_user(
                            username=usn,
                            email=student.email,
                            password=password,
                            first_name=student.s_fname[:30],
                            last_name=student.s_lname[:30],
                            is_staff=False,
                            is_superuser=False,
                        )
                        student.user = user
                        if cleaned_photo:
                            student.profile_photo = cleaned_photo
                        student.save()
                    log_audit(request, "student.register", usn, f"photo={bool(cleaned_photo)}")
                    login(request, user)
                    return redirect("my_attendance")
                except (IntegrityError, ValueError):
                    error = "Could not complete registration. Check your USN and cohort selection."

    return render(
        request,
        "StudentView/register.html",
        {
            "error": error,
            "form": form,
            "branches": branches,
            "years": years,
            "sections": sections,
        },
    )


@require_POST
def student_logout_view(request):
    if request.user.is_authenticated:
        log_audit(request, "auth.student_logout", request.user.username, "Student sign out")
    logout(request)
    return redirect("student_portal")


def student_checkin(request, token: str):
    session = _find_session_by_token(token)
    if not session:
        return render(
            request,
            "StudentView/status.html",
            {
                "status_type": "error",
                "title": UI_STRINGS["qr_invalid_title"],
                "message": UI_STRINGS["qr_invalid_message"],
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
                "title": UI_STRINGS["session_closed_title"],
                "message": UI_STRINGS["session_closed_message"].format(
                    course_code=session.course.code,
                    course_name=session.course.name,
                    faculty_name=session.course.faculty_name,
                ),
            },
        )

    if not session.is_token_valid(token):
        return render(
            request,
            "StudentView/status.html",
            {
                "status_type": "expired",
                "title": UI_STRINGS["qr_expired_title"],
                "message": UI_STRINGS["qr_expired_message"],
            },
        )

    eligible_qs = session.course.eligible_students()
    all_students = list(eligible_qs)
    marked_rolls = set(session.records.values_list("student_id", flat=True))
    students = [s for s in all_students if s.s_roll not in marked_rolls] + [
        s for s in all_students if s.s_roll in marked_rolls
    ]
    remaining_count = len(all_students) - len(marked_rolls)
    error = ""
    lockout_seconds = 0
    selected_roll = ""
    entered_pin_val = ""
    cookie_val, is_new_cookie = get_or_issue_device_cookie(request)
    ip_addr = get_client_ip(request)

    # Preselect logged-in student if they belong to this section
    if request.user.is_authenticated and not request.user.is_staff:
        prof = getattr(request.user, "student_profile", None)
        if prof and any(s.s_roll == prof.s_roll for s in all_students):
            selected_roll = prof.s_roll

    if request.method == "POST":
        roll = request.POST.get("student_roll", "").strip().upper()
        entered_pin = request.POST.get("pin_code", "").strip()
        device_id = request.POST.get("device_id", "").strip()
        selfie_data = request.POST.get("selfie_data", "").strip()
        selfie_file = request.FILES.get("selfie_file")
        selected_roll = roll
        entered_pin_val = entered_pin

        lock_id = roll or ip_addr
        locked, lockout_sec = is_pin_locked(session.id, lock_id)
        if locked:
            lockout_seconds = max(1, int(lockout_sec or 1))
            error = UI_STRINGS["pin_locked"].format(seconds=lockout_seconds)
        elif not roll:
            error = UI_STRINGS["roll_missing"]
        elif session.require_pin and entered_pin != session.pin_code:
            attempts = record_pin_failure(session.id, lock_id)
            remaining = max(0, getattr(settings, "PIN_MAX_ATTEMPTS", 5) - attempts)
            if remaining == 0:
                lockout_seconds = max(1, int(lockout_sec or getattr(settings, "PIN_LOCKOUT_SECONDS", 300)))
                error = UI_STRINGS["pin_wrong_locked"].format(seconds=lockout_seconds)
            else:
                error = UI_STRINGS["pin_wrong_remaining"].format(
                    remaining=remaining,
                    plural="" if remaining == 1 else "s",
                )
        else:
            clear_pin_failures(session.id, lock_id)
            student = eligible_qs.filter(s_roll=roll).first()
            if not student:
                error = UI_STRINGS["not_enrolled"]
            else:
                existing = AttendanceRecord.objects.filter(session=session, student=student).first()
                if existing:
                    resp = redirect("student_receipt", receipt_code=existing.receipt_code)
                    if is_new_cookie:
                        attach_device_cookie(resp, cookie_val)
                    return resp

                # Optional live check-in photo / selfie verification
                cleaned_selfie = None
                selfie_error = ""
                if selfie_data:
                    try:
                        cleaned_selfie = decode_data_url_photo(selfie_data)
                    except ValueError as exc:
                        selfie_error = str(exc)
                elif selfie_file:
                    try:
                        cleaned_selfie = sanitize_image_file(selfie_file)
                    except ValueError as exc:
                        selfie_error = str(exc)
                elif session.require_selfie:
                    selfie_error = "Please capture a quick verification photo before confirming your attendance."

                if selfie_error:
                    error = selfie_error
                else:
                    device_hash = build_device_hash(request, device_id)
                    cookie_hash = hash_value(cookie_val)

                    dup_device = (
                        AttendanceRecord.objects.filter(session=session)
                        .filter(Q(device_hash=device_hash) | Q(cookie_hash=cookie_hash))
                        .exclude(student=student)
                        .first()
                    )

                    ip_threshold = getattr(settings, "IP_SOFT_FLAG_THRESHOLD", 2)
                    same_ip_count = 0
                    if ip_addr not in ("127.0.0.1", "::1"):
                        same_ip_count = (
                            AttendanceRecord.objects.filter(session=session, ip_address=ip_addr)
                            .exclude(student=student)
                            .count()
                        )

                    # Classroom GPS geofence check (finite bounds + fail-closed when enforcement is on)
                    distance_m = None
                    gps_accuracy_m = None
                    geo_flag = ""
                    geo_blocked = False
                    max_acc = getattr(settings, "GPS_MAX_ACCURACY_M", 50)
                    if session.enable_geofence:
                        if session.latitude is None or session.longitude is None:
                            if session.enforce_geofence:
                                geo_blocked = True
                                error = UI_STRINGS["gps_missing_config"]
                            else:
                                geo_flag = "Classroom GPS coordinates missing"
                        else:
                            raw_lat = request.POST.get("latitude", "").strip()
                            raw_lon = request.POST.get("longitude", "").strip()
                            raw_acc = request.POST.get("accuracy", "").strip()
                            if raw_lat and raw_lon:
                                try:
                                    s_lat, s_lon = float(raw_lat), float(raw_lon)
                                    if not (math.isfinite(s_lat) and math.isfinite(s_lon)):
                                        raise ValueError("Non-finite coordinates")
                                    if not (-90.0 <= s_lat <= 90.0 and -180.0 <= s_lon <= 180.0):
                                        raise ValueError("Out-of-range coordinates")
                                    if raw_acc:
                                        acc_val = float(raw_acc)
                                        if not math.isfinite(acc_val) or acc_val < 0:
                                            raise ValueError("Invalid accuracy")
                                        gps_accuracy_m = acc_val
                                    distance_m = haversine_meters(session.latitude, session.longitude, s_lat, s_lon)
                                    if gps_accuracy_m is not None and gps_accuracy_m > max_acc:
                                        if session.enforce_geofence:
                                            geo_blocked = True
                                            error = UI_STRINGS["gps_low_accuracy"].format(accuracy=int(gps_accuracy_m))
                                        else:
                                            geo_flag = f"Low GPS accuracy (±{int(gps_accuracy_m)}m)"
                                    else:
                                        effective_radius = session.geofence_radius_m + (gps_accuracy_m or 0.0)
                                        if distance_m > effective_radius:
                                            if session.enforce_geofence:
                                                geo_blocked = True
                                                error = UI_STRINGS["gps_outside_room"].format(
                                                    distance=int(distance_m),
                                                    limit=int(effective_radius),
                                                )
                                            else:
                                                geo_flag = f"Outside classroom radius ({int(distance_m)}m > {int(effective_radius)}m)"
                                except ValueError:
                                    if session.enforce_geofence:
                                        geo_blocked = True
                                        error = UI_STRINGS["gps_invalid"]
                                    else:
                                        geo_flag = "Invalid GPS coordinates submitted"
                            else:
                                if session.enforce_geofence:
                                    geo_blocked = True
                                    error = UI_STRINGS["gps_required"]
                                else:
                                    geo_flag = "GPS location not provided"

                    if geo_blocked:
                        pass
                    elif dup_device and session.block_duplicate_device:
                        error = UI_STRINGS["device_already_used"]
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
                                    verification_photo=cleaned_selfie,
                                    is_flagged=is_flagged,
                                    flag_reason=flag_reason,
                                )
                        except IntegrityError:
                            record = AttendanceRecord.objects.get(session=session, student=student)

                        resp = redirect("student_receipt", receipt_code=record.receipt_code)
                        if is_new_cookie:
                            attach_device_cookie(resp, cookie_val)
                        return resp

    pin_len = len(session.pin_code) if session.pin_code and len(session.pin_code) in (4, 6) else 4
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
            "selected_roll": selected_roll,
            "entered_pin": entered_pin_val,
            "pin_len": pin_len,
            "pin_placeholder": "•" * pin_len,
            "seconds_until_expiry": session.seconds_until_expiry(),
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
    raw_roll = (record.student.s_roll or "").strip()
    masked_usn = f"{raw_roll[:-2]}\u2022\u2022" if len(raw_roll) >= 4 else "\u2022\u2022"
    response = render(
        request,
        "StudentView/receipt.html",
        {
            "record": record,
            "session": record.session,
            "masked_usn": masked_usn,
        },
    )
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def student_login_view(request):
    """Student authentication portal using linked USN account (case-insensitive)."""
    if request.user.is_authenticated:
        return redirect("my_attendance")
    error = ""
    next_url = request.GET.get("next") or request.POST.get("next") or ""
    ip_addr = get_client_ip(request)
    if request.method == "POST":
        raw_username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        locked, lockout_sec = is_login_locked(raw_username, ip_addr)
        if locked:
            error = f"Too many failed login attempts. Try again in {lockout_sec} seconds."
        else:
            user = authenticate(request, username=raw_username, password=password)
            if user is None and raw_username.upper() != raw_username:
                user = authenticate(request, username=raw_username.upper(), password=password)
            if user is not None and user.is_active:
                clear_login_failures(raw_username, ip_addr)
                login(request, user)
                log_audit(request, "auth.student_login", user.username, "Student portal sign in")
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect("my_attendance")
            record_login_failure(raw_username, ip_addr)
            log_audit(request, "auth.student_login_failed", raw_username or "unknown", "Invalid USN or password")
            error = "Invalid USN or password. Use uppercase or lowercase USN (e.g., SG23CSE001)."
    return render(
        request,
        "StudentView/student_login.html",
        {"error": error, "next": next_url, "demo_mode": bool(getattr(settings, "DEMO_MODE", False))},
    )


def my_attendance(request):
    """Authenticated student self-service lookup with live class banner, leave tracker & receipts."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), "/student-login/")

    student = None
    subject_rows = []
    overall_pct = 0.0
    total_held = 0
    total_attended = 0
    live_sessions = []
    leave_rows = []
    recent_receipts = []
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
            course_threshold = c.min_percent or threshold
            plan = attendance_recovery_plan(attended, held, course_threshold)
            if held == 0:
                plan["percentage"] = 0.0
            total_held += held
            total_attended += attended
            step_count = min(12, plan["classes_needed"])
            if held == 0:
                status_sentence = "No classes have been held yet."
            elif plan["is_shortage"]:
                n = plan["classes_needed"]
                status_sentence = f"Attend the next {n} class{'es' if n != 1 else ''} in a row to reach {course_threshold}%."
            elif plan["safe_to_miss"] == 0:
                status_sentence = f"You are on track at {plan['percentage']}%. Attend the next class to build a safe buffer."
            else:
                s = plan["safe_to_miss"]
                status_sentence = f"You are on track and can miss up to {s} class{'es' if s != 1 else ''}."
            subject_rows.append({
                "course": c,
                "held": held,
                "attended": attended,
                "course_threshold": course_threshold,
                "status_sentence": status_sentence,
                "recovery_steps": list(range(1, step_count + 1)),
                "recovery_overflow": max(0, plan["classes_needed"] - step_count),
                **plan,
            })
        overall = attendance_recovery_plan(total_attended, total_held, threshold)
        if total_held == 0:
            overall["percentage"] = 0.0
        overall_pct = overall["percentage"]
        overall_plan = overall
        overall_step_count = min(12, overall["classes_needed"])
        overall_steps = list(range(1, overall_step_count + 1))
        overall_overflow = max(0, overall["classes_needed"] - overall_step_count)

        live_sessions = list(
            AttendanceSession.objects.select_related("course")
            .filter(
                is_active=True,
                is_deleted=False,
                course__branch=student.s_branch,
                course__year=student.s_year,
                course__section=student.s_section,
            )
            .order_by("-started_at")[:3]
        )
        leave_rows = list(
            LeaveRequest.objects.select_related("session", "session__course")
            .filter(student=student)
            .order_by("-created_at")[:8]
        )
        recent_receipts = list(
            AttendanceRecord.objects.select_related("session", "session__course")
            .filter(student=student, session__is_deleted=False)
            .order_by("-marked_at")[:6]
        )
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
            "live_sessions": live_sessions,
            "leave_rows": leave_rows,
            "recent_receipts": recent_receipts,
            "error": error,
        },
    )


def qr_scanner_view(request):
    """In-browser PWA camera QR scanner using native BarcodeDetector API."""
    return render(request, "StudentView/scanner.html")


def submit_leave_view(request):
    """Authenticated Student Leave / On-Duty (OD) request portal with upload validation."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), "/student-login/")

    notice = ""
    error = ""
    reference_id = ""
    submitted_leave = None
    form_values = {
        "usn": "",
        "category": "medical",
        "leave_date": str(timezone.localdate()),
        "reason": "",
        "session_id": "",
    }
    valid_categories = {k for k, _ in LeaveRequest.CATEGORY_CHOICES}

    if request.method == "POST":
        if request.user.is_staff:
            usn = request.POST.get("usn", "").strip().upper()
            student = Student.objects.filter(s_roll=usn, is_active=True).first()
        else:
            student = getattr(request.user, "student_profile", None)
            usn = student.s_roll if student else ""

        category = request.POST.get("category", "medical").strip()
        raw_date = request.POST.get("leave_date", "").strip() or str(timezone.localdate())
        reason = request.POST.get("reason", "").strip()[:400]
        session_id = request.POST.get("session_id", "").strip()
        doc = request.FILES.get("supporting_document")
        form_values = {
            "usn": usn,
            "category": category,
            "leave_date": raw_date,
            "reason": reason,
            "session_id": session_id,
        }

        parsed_date = None
        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError:
            parsed_date = None

        cleaned_doc = None
        upload_error = ""
        if doc:
            try:
                cleaned_doc = validate_leave_upload(doc)
            except ValueError as exc:
                upload_error = str(exc)

        if not student:
            error = UI_STRINGS["leave_missing_student"].format(identifier=usn or request.user.username)
        elif category not in valid_categories:
            error = "Please select a valid Leave/OD category."
        elif parsed_date is None:
            error = "Please enter a valid leave date."
        elif not reason:
            error = UI_STRINGS["leave_missing_reason"]
        elif category == "medical" and not doc:
            error = UI_STRINGS["leave_medical_doc_required"]
        elif upload_error:
            error = upload_error
        else:
            session_obj = None
            if session_id:
                try:
                    session_obj = AttendanceSession.objects.filter(id=session_id, is_deleted=False).first()
                except (ValueError, TypeError):
                    session_obj = None
            lr = LeaveRequest.objects.create(
                student=student,
                session=session_obj,
                leave_date=parsed_date,
                category=category,
                reason=reason,
                supporting_document=cleaned_doc,
            )
            reference_id = f"LV-{str(lr.id).split('-')[0].upper()}"
            log_audit(request, "leave.submit", student.s_roll, f"cat={category} ref={reference_id}")
            submitted_leave = {
                "reference_id": reference_id,
                "usn": student.s_roll,
                "category": lr.get_category_display(),
                "leave_date": str(parsed_date),
                "session_label": f"{session_obj.course.code} ({session_obj.room})" if session_obj else "General (entire day)",
            }
            notice = UI_STRINGS["leave_submitted"].format(usn=student.s_roll, ref_id=reference_id)

    student_profile = getattr(request.user, "student_profile", None) if not request.user.is_staff else None
    sessions_qs = AttendanceSession.objects.select_related("course").filter(is_deleted=False)
    if student_profile:
        sessions_qs = sessions_qs.filter(
            course__branch=student_profile.s_branch,
            course__year=student_profile.s_year,
            course__section=student_profile.s_section,
        )
    recent_sessions = sessions_qs.order_by("-started_at")[:15]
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
            "form": form_values,
        },
    )


def add_manually_post(request):
    """Legacy route: never expose active QR tokens; redirect to scanner or home."""
    if AttendanceSession.objects.filter(is_active=True, is_deleted=False).exists():
        return redirect("qr_scanner")
    return redirect("student_portal")


def submitted(request):
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "success",
            "title": UI_STRINGS["submitted_title"],
            "message": UI_STRINGS["submitted_message"],
        },
    )
