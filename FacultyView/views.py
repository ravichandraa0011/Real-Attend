import csv
import hashlib
import io
import json
import math
import mimetypes
import re
import time
from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .models import (
    AcademicTerm,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Branch,
    Course,
    FacultyApplication,
    Holiday,
    InterventionNote,
    LeaveRequest,
    Section,
    Student,
    TimetableSlot,
    Year,
    generate_pin,
)
from .exports import (
    build_session_pdf_bytes,
    build_session_xlsx_bytes,
    build_shortage_xlsx_bytes,
)
from .utils import (
    api_staff_required,
    attendance_recovery_plan,
    build_checkin_url,
    calculate_absence_streak,
    clear_login_failures,
    compute_anomaly_score,
    csv_safe,
    decode_data_url_photo,
    generate_qr_png_bytes,
    get_client_ip,
    is_login_locked,
    log_audit,
    record_login_failure,
    risk_tier,
    sanitize_image_file,
    serialize_session_state,
    staff_required,
    user_owns_course,
    user_owns_session,
)

USN_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,23}$")


def _get_active_or_latest_session(session_id=None):
    qs = AttendanceSession.objects.select_related(
        "course", "course__branch", "course__year", "course__section"
    ).filter(is_deleted=False)
    if session_id:
        return get_object_or_404(qs, id=session_id)
    active = qs.filter(is_active=True).first()
    if active:
        active.check_auto_expire()
        if active.is_active:
            return active
    return qs.order_by("-started_at").first()


# ---------------------------------------------------------------------------
# Authentication Views
# ---------------------------------------------------------------------------


def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("faculty_view")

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
            if user is not None and user.is_active and user.is_staff:
                clear_login_failures(username, ip_addr)
                login(request, user)
                log_audit(request, "auth.login", username, "Faculty sign in")
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect("faculty_view")
            record_login_failure(username, ip_addr)
            log_audit(request, "auth.login_failed", username or "unknown", "Invalid faculty credentials")
            error = "Invalid faculty credentials. Please verify your username and password."

    return render(
        request,
        "FacultyView/login.html",
        {"error": error, "next": next_url, "demo_mode": bool(getattr(settings, "DEMO_MODE", False))},
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        log_audit(request, "auth.logout", request.user.username, "Faculty sign out")
    logout(request)
    return redirect("login")


def faculty_register_view(request):
    """Self-service faculty registration queued for HoD / Superuser approval."""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("faculty_view")

    error = ""
    submitted = False
    form_data = {"full_name": "", "username": "", "email": "", "department": "Computer Science & Engineering", "designation": "Assistant Professor", "employee_id": ""}
    branches = Branch.objects.all().order_by("code")

    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()[:120]
        username = request.POST.get("username", "").strip().lower()[:60]
        email = request.POST.get("email", "").strip().lower()[:120]
        department = request.POST.get("department", "").strip()[:80]
        designation = request.POST.get("designation", "Assistant Professor").strip()[:80]
        employee_id = request.POST.get("employee_id", "").strip().upper()[:40]
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")
        photo_file = request.FILES.get("photo")
        selfie_data = request.POST.get("selfie_data", "").strip()

        form_data = {
            "full_name": full_name,
            "username": username,
            "email": email,
            "department": department,
            "designation": designation,
            "employee_id": employee_id,
        }
        User = get_user_model()
        if not full_name or not username or not email:
            error = "Full name, username, and institutional email are required."
        elif not re.match(r"^[a-z0-9._-]{3,40}$", username):
            error = "Username must be 3–40 lowercase letters, digits, dots, underscores, or hyphens."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif password != confirm:
            error = "Passwords do not match."
        elif User.objects.filter(username__iexact=username).exists():
            error = f"Username '{username}' is already taken. Choose a different username."
        elif "@" not in email:
            error = "Please enter a valid email address."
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
                dept_obj = (
                    Branch.objects.filter(id=department).first()
                    if str(department).isdigit()
                    else Branch.objects.filter(Q(code__iexact=department) | Q(name__iexact=department)).first()
                )
                if not employee_id:
                    employee_id = f"SU-{username.upper()[:16]}"
                if FacultyApplication.objects.filter(employee_id=employee_id).exists():
                    error = f"Employee ID '{employee_id}' already has an application."
                else:
                    name_parts = full_name.split(None, 1)
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                        first_name=name_parts[0][:30],
                        last_name=(name_parts[1][:30] if len(name_parts) > 1 else ""),
                        is_staff=False,
                        is_superuser=False,
                        is_active=True,
                    )
                    FacultyApplication.objects.create(
                        user=user,
                        full_name=full_name,
                        email=email,
                        department=dept_obj,
                        designation=designation or "Assistant Professor",
                        employee_id=employee_id,
                        profile_photo=cleaned_photo,
                        status=FacultyApplication.STATUS_PENDING,
                    )
                    log_audit(request, "faculty.register", username, f"dept={dept_obj.code if dept_obj else ''} emp={employee_id}")
                    submitted = True

    return render(
        request,
        "FacultyView/faculty_register.html",
        {"error": error, "submitted": submitted, "form": form_data, "branches": branches},
    )


@staff_required
def faculty_approvals_view(request):
    """HoD / Superuser queue to approve or reject faculty registration requests."""
    if not request.user.is_superuser:
        return custom_403(request, None)

    notice = ""
    error = ""
    if request.method == "POST":
        app_id = request.POST.get("application_id", "")
        decision = request.POST.get("decision", "")
        review_note = request.POST.get("review_note", "").strip()[:240]
        course_ids = request.POST.getlist("course_ids")
        try:
            app = FacultyApplication.objects.select_related("user").get(id=app_id)
        except (FacultyApplication.DoesNotExist, ValueError):
            error = "Application record not found."
        else:
            if decision == FacultyApplication.STATUS_APPROVED:
                app.status = FacultyApplication.STATUS_APPROVED
                app.reviewed_by = request.user.username
                app.review_note = review_note
                app.reviewed_at = timezone.now()
                app.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at"])
                app.user.is_staff = True
                app.user.save(update_fields=["is_staff"])
                if course_ids:
                    Course.objects.filter(id__in=course_ids).update(faculty=app.user, faculty_name=app.full_name)
                log_audit(request, "faculty.approve", app.user.username, f"courses={len(course_ids)}")
                notice = f"Approved {app.full_name} ({app.user.username}) as faculty."
            elif decision == FacultyApplication.STATUS_REJECTED:
                app.status = FacultyApplication.STATUS_REJECTED
                app.reviewed_by = request.user.username
                app.review_note = review_note
                app.reviewed_at = timezone.now()
                app.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at"])
                app.user.is_staff = False
                app.user.save(update_fields=["is_staff"])
                log_audit(request, "faculty.reject", app.user.username, review_note or "Rejected by HoD")
                notice = f"Rejected application for {app.full_name}."

    applications = list(FacultyApplication.objects.select_related("user").all())
    courses = list(Course.objects.select_related("branch", "year", "section").all().order_by("code"))
    return render(
        request,
        "FacultyView/approvals.html",
        {
            "active_nav": "approvals",
            "applications": applications,
            "pending_count": sum(1 for a in applications if a.status == FacultyApplication.STATUS_PENDING),
            "approved_count": sum(1 for a in applications if a.status == FacultyApplication.STATUS_APPROVED),
            "rejected_count": sum(1 for a in applications if a.status == FacultyApplication.STATUS_REJECTED),
            "courses": courses,
            "notice": notice,
            "error": error,
        },
    )


def _serve_protected_file(file_field, inline_safe: bool = False):
    if not file_field:
        raise Http404("File not found.")
    try:
        fh = file_field.open("rb")
    except (OSError, ValueError) as exc:
        raise Http404("File unavailable.") from exc
    guessed, _ = mimetypes.guess_type(file_field.name)
    content_type = guessed or "application/octet-stream"
    resp = FileResponse(fh, content_type=content_type)
    disp = "inline" if inline_safe else "attachment"
    filename = file_field.name.rsplit("/", 1)[-1]
    resp["Content-Disposition"] = f'{disp}; filename="{filename}"'
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Content-Security-Policy"] = "default-src 'none'; sandbox"
    resp["Cache-Control"] = "private, no-store, max-age=0"
    return resp


def serve_leave_doc(request, leave_id):
    if not request.user.is_authenticated:
        return custom_403(request, None)
    lr = get_object_or_404(LeaveRequest.objects.select_related("student", "session", "session__course"), id=leave_id)
    allowed = False
    if request.user.is_superuser:
        allowed = True
    elif request.user.is_staff:
        if lr.session:
            allowed = user_owns_session(request.user, lr.session)
        else:
            allowed = Course.objects.filter(
                faculty=request.user,
                branch=lr.student.s_branch,
                year=lr.student.s_year,
                section=lr.student.s_section,
            ).exists()
    elif lr.student.user_id == request.user.id:
        allowed = True
    if not allowed:
        return custom_403(request, None)
    is_img = lr.supporting_document.name.lower().endswith((".jpg", ".jpeg", ".png")) if lr.supporting_document else False
    return _serve_protected_file(lr.supporting_document, inline_safe=is_img)


def serve_student_photo(request, s_roll):
    if not request.user.is_authenticated:
        return custom_403(request, None)
    student = get_object_or_404(Student, s_roll=s_roll.upper())
    if not (request.user.is_staff or student.user_id == request.user.id):
        return custom_403(request, None)
    return _serve_protected_file(student.profile_photo, inline_safe=True)


def serve_record_selfie(request, receipt_code):
    if not request.user.is_authenticated:
        return custom_403(request, None)
    rec = get_object_or_404(
        AttendanceRecord.objects.select_related("student", "session", "session__course"),
        receipt_code=receipt_code,
    )
    allowed = (
        request.user.is_superuser
        or (request.user.is_staff and user_owns_session(request.user, rec.session))
        or (rec.student.user_id == request.user.id)
    )
    if not allowed:
        return custom_403(request, None)
    return _serve_protected_file(rec.verification_photo, inline_safe=True)


def serve_faculty_app_photo(request, app_id):
    if not request.user.is_authenticated:
        return custom_403(request, None)
    app = get_object_or_404(FacultyApplication, id=app_id)
    if not (request.user.is_superuser or app.user_id == request.user.id):
        return custom_403(request, None)
    return _serve_protected_file(app.profile_photo, inline_safe=True)


# ---------------------------------------------------------------------------
# Faculty Pages (Protected)
# ---------------------------------------------------------------------------


@staff_required
def faculty_dashboard(request):
    session_param = request.GET.get("session")
    if session_param:
        session = _get_active_or_latest_session(session_param)
        if not user_owns_session(request.user, session):
            return custom_403(request, None)
    else:
        qs = AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        ).filter(is_deleted=False)
        if not request.user.is_superuser:
            qs = qs.filter(course__faculty=request.user)
        active = qs.filter(is_active=True).first()
        if active:
            active.check_auto_expire()
        session = active if (active and active.is_active) else qs.order_by("-started_at").first()

    courses_qs = Course.objects.select_related("branch", "year", "section").all()
    recent_qs = AttendanceSession.objects.select_related("course").filter(is_deleted=False).order_by("-started_at")
    if not request.user.is_superuser:
        courses_qs = courses_qs.filter(faculty=request.user)
        recent_qs = recent_qs.filter(course__faculty=request.user)
    courses = courses_qs
    recent_sessions = recent_qs[:8]

    state = None
    if session:
        state = serialize_session_state(request, session)

    return render(
        request,
        "FacultyView/dashboard.html",
        {
            "active_nav": "dashboard",
            "session": session,
            "state_data": state,
            "state": state,
            "courses": courses,
            "recent_sessions": recent_sessions,
            "total_students": Student.objects.filter(is_active=True).count(),
            "total_sessions": AttendanceSession.objects.filter(is_deleted=False).count(),
            "can_simulate": bool(getattr(settings, "DEMO_MODE", False)),
            "pending_approvals": FacultyApplication.objects.filter(status=FacultyApplication.STATUS_PENDING).count() if request.user.is_superuser else 0,
        },
    )


@staff_required
def projector_view(request, session_id):
    import hashlib
    import ipaddress
    from urllib.parse import urlparse

    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return custom_403(request, None)
    state = serialize_session_state(request, session)

    # Short audience-safe address: never expose /checkin/<token>/, raw tokens, or LAN IPs on the projector screen.
    public_base = (getattr(settings, "PUBLIC_BASE_URL", "") or "").strip()
    if public_base:
        parsed = urlparse(public_base)
        host_label = parsed.netloc or parsed.path.strip("/")
    else:
        raw_host = request.get_host().split(":")[0]
        try:
            ipaddress.ip_address(raw_host)
            host_label = ""
        except ValueError:
            host_label = "" if raw_host in ("localhost", "testserver") else raw_host
    short_address = f"{host_label}/scan/" if host_label else "Open /scan/ in browser"
    qr_version = hashlib.sha256(state["qr_token"].encode("utf-8")).hexdigest()[:12]

    projector_state = {
        "session_id": state["session_id"],
        "course_code": state["course_code"],
        "course_name": state["course_name"],
        "faculty_name": state["faculty_name"],
        "room": state["room"],
        "is_active": state["is_active"],
        "rotate_interval_sec": state["rotate_interval_sec"],
        "seconds_remaining": state["seconds_remaining"],
        "require_pin": state["require_pin"],
        "pin_code": state["pin_code"] if state["is_active"] else "",
        "present_count": state["present_count"],
        "total_eligible": state["total_eligible"],
        "has_roster": state["has_roster"],
        "percentage": state["percentage"],
        "short_address": short_address,
        "qr_version": qr_version,
    }
    response = render(
        request,
        "FacultyView/projector.html",
        {
            "session": session,
            "state": projector_state,
            "state_data": projector_state,
            "short_address": short_address,
            "qr_version": qr_version,
        },
    )
    response["Cache-Control"] = "no-store"
    return response


@staff_required
def history_view(request):
    course_filter = request.GET.get("course", "").strip()
    courses_qs = Course.objects.select_related("branch", "year", "section").all()
    sessions_qs = (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .filter(is_deleted=False)
        .annotate(
            records_count=Count("records", filter=~Q(records__status=AttendanceRecord.STATUS_PENDING)),
            flagged_total=Count(
                "records",
                filter=Q(records__is_flagged=True, records__flag_resolved_at__isnull=True),
            ),
        )
        .order_by("-started_at")
    )
    if not request.user.is_superuser:
        courses_qs = courses_qs.filter(faculty=request.user)
        sessions_qs = sessions_qs.filter(course__faculty=request.user)
    courses = list(courses_qs)
    if course_filter:
        sessions_qs = sessions_qs.filter(course__code=course_filter)

    # Precompute eligible student counts per cohort in 1 query (eliminates N+1)
    cohort_counts = {
        (row["s_branch_id"], row["s_year_id"], row["s_section_id"]): row["cnt"]
        for row in Student.objects.filter(is_active=True)
        .values("s_branch_id", "s_year_id", "s_section_id")
        .annotate(cnt=Count("s_roll"))
    }

    sessions = list(sessions_qs)
    session_rows = []
    trend_points = []
    total_pct_sum = 0.0
    counted_sessions = 0
    total_flagged = 0

    for s in sessions:
        s.check_auto_expire()
        eligible = cohort_counts.get((s.course.branch_id, s.course.year_id, s.course.section_id), 0)
        pct = min(100.0, round((s.records_count / eligible) * 100, 1)) if eligible else None
        flagged = s.flagged_total
        total_flagged += flagged
        if eligible > 0 and pct is not None:
            total_pct_sum += pct
            counted_sessions += 1
        session_rows.append(
            {
                "session": s,
                "eligible": eligible,
                "present": s.records_count,
                "absent": max(0, eligible - s.records_count),
                "percentage": pct,
                "bar_width": min(100.0, pct) if pct is not None else 0.0,
                "flagged": flagged,
            }
        )

    avg_rate = round(total_pct_sum / counted_sessions, 1) if counted_sessions else 0.0

    for row in reversed([r for r in session_rows if r["eligible"] > 0][:10]):
        s = row["session"]
        trend_points.append(
            {
                "label": s.course.code,
                "date": s.started_at.strftime("%d %b"),
                "percentage": row["percentage"],
                "present": row["present"],
                "eligible": row["eligible"],
            }
        )

    return render(
        request,
        "FacultyView/history.html",
        {
            "active_nav": "history",
            "session_rows": session_rows,
            "courses": courses,
            "course_filter": course_filter,
            "avg_rate": avg_rate,
            "total_sessions": len(session_rows),
            "total_flagged": total_flagged,
            "trend_points": trend_points,
        },
    )


@staff_required
def roster_view(request):
    error = ""
    notice = request.GET.get("notice", "")[:120]

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add_student":
            roll = request.POST.get("s_roll", "").strip().upper()
            fname = request.POST.get("s_fname", "").strip()[:40]
            lname = request.POST.get("s_lname", "").strip()[:40]
            email = request.POST.get("email", "").strip()[:120]
            branch_id = request.POST.get("branch_id")
            year_id = request.POST.get("year_id")
            section_id = request.POST.get("section_id")

            if not USN_PATTERN.match(roll):
                error = "Invalid USN format. Use 3–24 uppercase letters/numbers (e.g., SG23CSE181)."
            elif not (fname and branch_id and year_id and section_id):
                error = "Please fill all required student fields."
            else:
                try:
                    Student.objects.create(
                        s_roll=roll,
                        s_fname=fname,
                        s_lname=lname,
                        email=email or f"{roll.lower()}@sharnbasvauniversity.edu.in",
                        s_branch_id=branch_id,
                        s_year_id=year_id,
                        s_section_id=section_id,
                    )
                    return redirect(f"{reverse('roster_view')}?notice=Added+{roll}")
                except (IntegrityError, ValueError):
                    error = f"A student with USN {roll} already exists or invalid cohort selected."

        elif action == "edit_student":
            roll = request.POST.get("s_roll", "").strip().upper()
            student = Student.objects.filter(s_roll=roll).first()
            if not student:
                error = "Student record not found."
            else:
                fname = request.POST.get("s_fname", "").strip()[:40]
                if not fname:
                    error = "First name is required."
                else:
                    student.s_fname = fname
                    student.s_lname = request.POST.get("s_lname", "").strip()[:40]
                    student.email = request.POST.get("email", "").strip()[:120]
                    student.s_branch_id = request.POST.get("branch_id") or student.s_branch_id
                    student.s_year_id = request.POST.get("year_id") or student.s_year_id
                    student.s_section_id = request.POST.get("section_id") or student.s_section_id
                    student.save()
                    return redirect(f"{reverse('roster_view')}?notice=Updated+{roll}")

        elif action == "delete_student":
            roll = request.POST.get("s_roll", "").strip().upper()
            deleted, _ = Student.objects.filter(s_roll=roll).delete()
            if deleted:
                return redirect(f"{reverse('roster_view')}?notice=Removed+{roll}")
            error = "Student not found."

        elif action == "import_csv":
            upload = request.FILES.get("csv_file")
            if not upload:
                error = "Please choose a CSV file to upload."
            elif upload.size > 2 * 1024 * 1024:
                error = "CSV file must be smaller than 2 MB."
            else:
                try:
                    decoded = upload.read().decode("utf-8-sig")
                    reader = csv.DictReader(io.StringIO(decoded))
                    required_cols = {"usn", "first_name", "branch", "year", "section"}
                    headers = {h.strip().lower() for h in (reader.fieldnames or [])}
                    if not required_cols.issubset(headers):
                        error = "CSV must contain headers: usn, first_name, last_name, email, branch, year, section."
                    else:
                        branches_map = {b.code.upper(): b for b in Branch.objects.all()}
                        years_map = {str(y.year): y for y in Year.objects.all()}
                        sections_map = {s.section.upper(): s for s in Section.objects.all()}
                        imported = 0
                        skipped = 0
                        for row in reader:
                            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                            roll = norm.get("usn", "").upper()
                            fname = norm.get("first_name", "")[:40]
                            lname = norm.get("last_name", "")[:40]
                            email = norm.get("email", "")[:120]
                            branch = branches_map.get(norm.get("branch", "").upper())
                            year = years_map.get(norm.get("year", ""))
                            section = sections_map.get(norm.get("section", "").upper())
                            if not (USN_PATTERN.match(roll) and fname and branch and year and section):
                                skipped += 1
                                continue
                            Student.objects.update_or_create(
                                s_roll=roll,
                                defaults={
                                    "s_fname": fname,
                                    "s_lname": lname,
                                    "email": email or f"{roll.lower()}@sharnbasvauniversity.edu.in",
                                    "s_branch": branch,
                                    "s_year": year,
                                    "s_section": section,
                                    "is_active": True,
                                },
                            )
                            imported += 1
                        return redirect(f"{reverse('roster_view')}?notice=Imported+{imported}+students+({skipped}+skipped)")
                except (UnicodeDecodeError, csv.Error):
                    error = "Could not read CSV file. Ensure it is UTF-8 encoded."

        elif action == "add_course":
            code = request.POST.get("code", "").strip().upper()[:20]
            name = request.POST.get("name", "").strip()[:140]
            faculty_name = request.POST.get("faculty_name", "").strip()[:100] or "Faculty"
            branch_id = request.POST.get("branch_id")
            year_id = request.POST.get("year_id")
            section_id = request.POST.get("section_id")
            try:
                credits = max(1, min(6, int(request.POST.get("credits", "3"))))
            except ValueError:
                credits = 3
            if code and name and branch_id and year_id and section_id:
                try:
                    Course.objects.create(
                        code=code,
                        name=name,
                        faculty_name=faculty_name,
                        faculty=request.user,
                        branch_id=branch_id,
                        year_id=year_id,
                        section_id=section_id,
                        credits=credits,
                    )
                    return redirect(f"{reverse('roster_view')}?notice=Course+{code}+created")
                except (IntegrityError, ValueError):
                    error = f"Could not create course {code}. Code may already exist."
            else:
                error = "Please fill all required course fields."

        elif action == "delete_course":
            cid = request.POST.get("course_id")
            course = Course.objects.filter(id=cid).first()
            if not course:
                error = "Course not found."
            elif not user_owns_course(request.user, course):
                error = "You do not have permission to delete this course."
            else:
                code = course.code
                course.delete()
                log_audit(request, "course.delete", code, "Removed course from roster")
                return redirect(f"{reverse('roster_view')}?notice=Course+removed")

    return render(
        request,
        "FacultyView/roster.html",
        _build_roster_context(request, error=error, notice=notice),
    )


@staff_required
@require_GET
def download_sample_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="SU_Student_Import_Sample.csv"'
    writer = csv.writer(response)
    writer.writerow(["usn", "first_name", "last_name", "email", "branch", "year", "section"])
    writer.writerow(["SG23CSE181", "Vinayak", "Kulkarni", "sg23cse181@sharnbasvauniversity.edu.in", "CSE", "3", "A"])
    writer.writerow(["SG23CSE182", "Spoorthi", "Patil", "sg23cse182@sharnbasvauniversity.edu.in", "CSE", "3", "A"])
    return response


@staff_required
@require_GET
def export_shortage_csv(request):
    """Export Excel-safe CSV of all students below the minimum attendance threshold."""
    ctx = _build_roster_context(request)
    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    shortage_rows = [r for r in ctx["student_rows"] if r["is_shortage"]]

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="SU_Shortage_List_Below_{threshold}pct.csv"'
    response.write("\ufeff")

    writer = csv.writer(response)
    writer.writerow([csv_safe(f"{settings.INSTITUTION_NAME}, {settings.INSTITUTION_LOCATION}")])
    writer.writerow([f"Attendance Shortage Report (Below {threshold}%)"])
    writer.writerow(["Generated", timezone.now().strftime("%d %b %Y, %H:%M IST"), "Count", len(shortage_rows)])
    writer.writerow([])
    writer.writerow(["USN", "Student Name", "Branch", "Year", "Section", "Email", "Attended", "Total Classes", "Attendance %"])
    for row in shortage_rows:
        st = row["student"]
        writer.writerow([
            csv_safe(st.s_roll),
            csv_safe(st.full_name),
            csv_safe(st.s_branch.code),
            st.s_year.year,
            csv_safe(st.s_section.section),
            csv_safe(st.email),
            row["attended"],
            row["total_classes"],
            f"{row['percentage']}%",
        ])
    return response


def _build_roster_context(request, error="", notice=""):
    branch_filter = request.GET.get("branch", "")
    year_filter = request.GET.get("year", "")
    section_filter = request.GET.get("section", "")

    students_qs = Student.objects.select_related("s_branch", "s_year", "s_section").filter(is_active=True)
    if branch_filter:
        students_qs = students_qs.filter(s_branch__code=branch_filter)
    if year_filter.isdigit():
        students_qs = students_qs.filter(s_year__year=int(year_filter))
    if section_filter:
        students_qs = students_qs.filter(s_section__section=section_filter)

    students = list(students_qs.order_by("s_roll"))

    sessions_by_cohort = defaultdict(int)
    for s in AttendanceSession.objects.select_related("course"):
        key = (s.course.branch_id, s.course.year_id, s.course.section_id)
        sessions_by_cohort[key] += 1

    # Cohort-accurate confirmed attendance count (pending records excluded until confirmed)
    attended_by_key = defaultdict(int)
    for row in AttendanceRecord.objects.exclude(status=AttendanceRecord.STATUS_PENDING).select_related("session__course").values(
        "student_id",
        "session__course__branch_id",
        "session__course__year_id",
        "session__course__section_id",
    ).annotate(c=Count("id")):
        key = (
            row["student_id"],
            row["session__course__branch_id"],
            row["session__course__year_id"],
            row["session__course__section_id"],
        )
        attended_by_key[key] = row["c"]

    student_rows = []
    low_count = 0
    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    for st in students:
        cohort_key = (st.s_branch_id, st.s_year_id, st.s_section_id)
        total_cls = sessions_by_cohort.get(cohort_key, 0)
        attended = attended_by_key.get((st.s_roll, *cohort_key), 0)
        pct = round((attended / total_cls) * 100, 1) if total_cls > 0 else 100.0
        is_shortage = total_cls > 0 and pct < threshold
        if is_shortage:
            low_count += 1
        student_rows.append(
            {
                "student": st,
                "attended": attended,
                "total_classes": total_cls,
                "percentage": pct,
                "is_shortage": is_shortage,
            }
        )

    return {
        "active_nav": "roster",
        "student_rows": student_rows,
        "courses": Course.objects.select_related("branch", "year", "section").all(),
        "branches": Branch.objects.all(),
        "years": Year.objects.all(),
        "sections": Section.objects.all(),
        "branch_filter": branch_filter,
        "year_filter": year_filter,
        "section_filter": section_filter,
        "low_count": low_count,
        "total_count": len(student_rows),
        "error": error,
        "notice": notice,
    }


@staff_required
def session_report_view(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return custom_403(request, None)
    state = serialize_session_state(request, session)
    response = render(
        request,
        "FacultyView/report.html",
        {
            "session": session,
            "state": state,
            "generated_at": timezone.now().strftime("%d %b %Y, %H:%M IST"),
        },
    )
    response["Cache-Control"] = "no-store"
    return response


def add_manually(request):
    """Legacy route: never expose active QR tokens; direct users to the camera scanner."""
    if AttendanceSession.objects.filter(is_active=True, is_deleted=False).exists():
        return redirect("qr_scanner")
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "info",
            "title": "No active attendance session",
            "message": "Ask your faculty member to start a session and display the classroom QR code.",
        },
    )


# ---------------------------------------------------------------------------
# Branded Error Handlers
# ---------------------------------------------------------------------------


def custom_404(request, exception):
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "error",
            "title": "Page not found (404)",
            "message": "The requested page or attendance link does not exist. Verify the URL or return to the portal home.",
        },
        status=404,
    )


def custom_403(request, exception):
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "error",
            "title": "Access denied (403)",
            "message": "Faculty credentials are required to view this resource.",
        },
        status=403,
    )


def custom_500(request):
    return render(
        request,
        "StudentView/status.html",
        {
            "status_type": "error",
            "title": "Unexpected server error",
            "message": "Something went wrong while processing your request. Please try again in a moment.",
        },
        status=500,
    )


# ---------------------------------------------------------------------------
# Protected JSON & Media API Endpoints
# ---------------------------------------------------------------------------


@api_staff_required
@require_POST
def api_start_session(request):
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else request.POST
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    course_id = payload.get("course_id")
    room = str(payload.get("room", "LH-101")).strip()[:40] or "LH-101"
    notes = str(payload.get("notes", "")).strip()[:240]

    try:
        rotate_sec = int(payload.get("rotate_interval_sec", 20))
    except (ValueError, TypeError):
        rotate_sec = 20
    allowed_rotations = (0, 15, 20, 30, 60) if settings.DEBUG else (15, 20, 30, 60)
    if rotate_sec not in allowed_rotations:
        rotate_sec = 20

    try:
        duration_min = int(payload.get("duration_minutes", 50))
    except (ValueError, TypeError):
        duration_min = 50

    require_pin = str(payload.get("require_pin", "true")).lower() in ("true", "1", "yes", "on")
    pin_digits = 6 if str(payload.get("pin_digits", "4")) == "6" else 4
    block_dup = str(payload.get("block_duplicate_device", "true")).lower() in ("true", "1", "yes", "on")

    course = get_object_or_404(Course, id=course_id)
    if not user_owns_course(request.user, course):
        return JsonResponse({"error": "You do not own this course."}, status=403)

    AttendanceSession.objects.filter(course=course, is_active=True).update(
        is_active=False, ended_at=timezone.now()
    )

    expires_at = None
    if duration_min in (10, 20, 50, 90):
        expires_at = timezone.now() + timedelta(minutes=duration_min)

    enable_geofence = str(payload.get("enable_geofence", "false")).lower() in ("true", "1", "yes", "on")
    enforce_geofence = str(payload.get("enforce_geofence", "false")).lower() in ("true", "1", "yes", "on")
    require_selfie = str(payload.get("require_selfie", "false")).lower() in ("true", "1", "yes", "on")
    try:
        lat = float(payload["latitude"]) if payload.get("latitude") not in (None, "") else None
        lon = float(payload["longitude"]) if payload.get("longitude") not in (None, "") else None
        radius_m = max(20, min(2000, int(payload.get("geofence_radius_m", 100))))
    except (ValueError, TypeError):
        lat, lon, radius_m = None, None, 100
    if lat is not None and (not math.isfinite(lat) or not (-90.0 <= lat <= 90.0)):
        return JsonResponse({"error": "Classroom latitude must be between -90 and 90."}, status=400)
    if lon is not None and (not math.isfinite(lon) or not (-180.0 <= lon <= 180.0)):
        return JsonResponse({"error": "Classroom longitude must be between -180 and 180."}, status=400)
    if enable_geofence and (lat is None or lon is None):
        return JsonResponse(
            {"error": "Classroom GPS latitude and longitude are required when geofencing is enabled."},
            status=400,
        )

    session = AttendanceSession.objects.create(
        course=course,
        room=room,
        expires_at=expires_at,
        created_by=request.user.username,
        rotate_interval_sec=rotate_sec if rotate_sec in (0, 15, 20, 30, 60) else 20,
        require_pin=require_pin,
        pin_code=generate_pin(pin_digits),
        block_duplicate_device=block_dup,
        enable_geofence=enable_geofence,
        latitude=lat,
        longitude=lon,
        geofence_radius_m=radius_m,
        enforce_geofence=enforce_geofence,
        require_selfie=require_selfie,
        notes=notes,
    )
    log_audit(request, "session.start", f"{course.code} ({room})", f"pin={require_pin} selfie={require_selfie} geo={enable_geofence} r={radius_m}m")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_GET
def api_health(request):
    """Minimal liveness probe — leaks no internal counts or metadata."""
    AttendanceSession.objects.exists()
    return JsonResponse({"status": "ok"})


@api_staff_required
@require_GET
def api_health_ready(request):
    """Staff-only deep readiness probe checking DB and shared cache connectivity."""
    from django.core.cache import cache
    from django.db import connection

    checks = {"database": False, "cache": False}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        checks["database"] = True
    except Exception:
        checks["database"] = False
    try:
        cache.set("su_ready_probe", "1", timeout=10)
        checks["cache"] = cache.get("su_ready_probe") == "1"
    except Exception:
        checks["cache"] = False
    ok = all(checks.values())
    return JsonResponse({"status": "ready" if ok else "degraded", "checks": checks}, status=200 if ok else 503)


@api_staff_required
@require_GET
def api_session_state(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden: you do not own this session."}, status=403)
    payload = serialize_session_state(request, session)
    # Hash only meaningful state fields (exclude per-second countdowns) so ETag returns 304
    stable = {
        k: v
        for k, v in payload.items()
        if k not in ("seconds_remaining", "seconds_until_expiry")
    }
    stable_json = json.dumps(stable, separators=(",", ":"), sort_keys=True)
    etag = f'"{hashlib.md5(stable_json.encode("utf-8")).hexdigest()}"'
    if request.META.get("HTTP_IF_NONE_MATCH") == etag:
        response = HttpResponse(status=304)
        response["ETag"] = etag
        response["Cache-Control"] = "no-store"
        return response
    body = json.dumps(payload, separators=(",", ":"))
    response = HttpResponse(body, content_type="application/json")
    response["ETag"] = etag
    response["Cache-Control"] = "no-store"
    return response


@api_staff_required
@require_POST
def api_extend_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    if not session.is_active:
        return JsonResponse({"error": "Cannot extend a closed session."}, status=400)
    before_exp = session.expires_at.isoformat() if session.expires_at else "none"
    base = session.expires_at if session.expires_at and session.expires_at > timezone.now() else timezone.now()
    session.expires_at = base + timedelta(minutes=15)
    session.save(update_fields=["expires_at"])
    log_audit(request, "session.extend", session.course.code, f"before={before_exp} after={session.expires_at.isoformat()}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_GET
def api_session_qr(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    session.refresh_token_if_needed()
    url = build_checkin_url(request, session)
    png_bytes = generate_qr_png_bytes(url, cache_token=session.qr_token)
    response = HttpResponse(png_bytes, content_type="image/png")
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


@api_staff_required
@require_POST
def api_rotate_qr(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    if session.check_auto_expire() or not session.is_active:
        return JsonResponse({"error": "Session has already ended."}, status=400)
    session.refresh_token_if_needed(force=True)
    log_audit(request, "qr.rotate", session.course.code, f"present={session.present_count}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_POST
def api_regenerate_pin(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    if session.check_auto_expire() or not session.is_active:
        return JsonResponse({"error": "Session has already ended."}, status=400)
    session.regenerate_pin()
    log_audit(request, "pin.regenerate", session.course.code, f"present={session.present_count}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_POST
def api_end_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    before = session.present_count
    if session.is_active:
        session.end_session()
    log_audit(request, "session.end", session.course.code, f"before={before} after={session.present_count}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_POST
def api_reopen_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else request.POST
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = {}
    reason = str(payload.get("reason", "")).strip()[:200]
    if timezone.localdate(session.started_at) != timezone.localdate():
        return JsonResponse(
            {"error": "Sessions can only be reopened on the same calendar day they started."},
            status=400,
        )
    if not reason:
        return JsonResponse({"error": "A reason is required to reopen a closed session."}, status=400)
    before = session.present_count
    session.is_active = True
    session.ended_at = None
    session.expires_at = timezone.now() + timedelta(minutes=50)
    session.save(update_fields=["is_active", "ended_at", "expires_at"])
    session.refresh_token_if_needed(force=True)
    log_audit(request, "session.reopen", session.course.code, f"before={before} reason={reason}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_POST
def api_delete_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    before = session.present_count
    session.is_active = False
    session.is_deleted = True
    session.deleted_at = timezone.now()
    session.deleted_by = request.user.username
    session.save(update_fields=["is_active", "is_deleted", "deleted_at", "deleted_by"])
    log_audit(request, "session.soft_delete", session.course.code, f"before={before} records_preserved=True")
    return JsonResponse({"ok": True})


@api_staff_required
@require_POST
def api_simulate_checkin(request, session_id):
    """Demo-only live check-in simulator (clean QR scan or shared-device proxy alert)."""
    if not getattr(settings, "DEMO_MODE", False):
        return JsonResponse({"error": "Demo simulator is available only when DEMO_MODE is enabled."}, status=403)
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    if not session.is_active:
        return JsonResponse({"error": "Start or reopen the session before simulating check-ins."}, status=400)
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = {}
    mode = str(payload.get("mode", "clean")).strip().lower()
    marked_rolls = set(session.records.values_list("student_id", flat=True))
    next_student = session.course.eligible_students().exclude(s_roll__in=marked_rolls).first()
    if not next_student:
        return JsonResponse({"error": "All students in this section are already marked."}, status=400)

    is_proxy = mode == "proxy"
    existing_ref = session.records.first() if is_proxy else None
    ref_roll = existing_ref.student_id if existing_ref else "SG23CSE001"
    rec = AttendanceRecord.objects.create(
        session=session,
        student=next_student,
        method=AttendanceRecord.METHOD_QR,
        status=AttendanceRecord.STATUS_PENDING if is_proxy else AttendanceRecord.STATUS_PRESENT,
        marked_by="demo-sim",
        ip_address="10.10.4.250" if is_proxy else f"10.10.4.{(len(marked_rolls) % 200) + 10}",
        device_hash=existing_ref.device_hash if (is_proxy and existing_ref) else f"sim-dev-{next_student.s_roll.lower()}",
        cookie_hash=existing_ref.cookie_hash if (is_proxy and existing_ref) else f"sim-ck-{next_student.s_roll.lower()}",
        is_flagged=is_proxy,
        flag_reason=f"Simulated shared device also used by {ref_roll}" if is_proxy else "",
    )
    log_audit(request, f"demo.simulate_{mode}", f"{session.course.code}:{next_student.s_roll}", "Live demo simulation")
    return JsonResponse({
        "ok": True,
        "simulated_roll": next_student.s_roll,
        "simulated_name": next_student.full_name,
        "mode": mode,
        "state": serialize_session_state(request, session),
    })


@api_staff_required
@require_POST
def api_toggle_student(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    roll = str(payload.get("roll", "")).strip().upper()
    desired = str(payload.get("status", "")).strip().lower()
    reason = str(payload.get("reason", "")).strip()[:160]
    if not reason:
        return JsonResponse({"error": "A reason is required for every manual attendance edit or flag decision."}, status=400)
    student = session.course.eligible_students().filter(s_roll=roll).first()
    if not student:
        return JsonResponse({"error": "Student does not belong to this course cohort."}, status=400)

    before = session.present_count
    existing = AttendanceRecord.objects.filter(session=session, student=student).first()
    if desired == "confirm":
        if not existing:
            return JsonResponse({"error": "No record to confirm."}, status=404)
        existing.status = AttendanceRecord.STATUS_PRESENT
        existing.marked_by = request.user.username
        existing.save(update_fields=["status", "marked_by"])
        action = "confirmed"
    elif desired == "reject_flag":
        if not existing:
            return JsonResponse({"error": "No pending record to reject."}, status=404)
        if not reason:
            return JsonResponse({"error": "A reason is required to reject a flagged check-in."}, status=400)
        existing.delete()
        action = "rejected_flag"
    elif desired in (AttendanceRecord.STATUS_PRESENT, AttendanceRecord.STATUS_LATE):
        if existing:
            existing.status = desired
            existing.method = AttendanceRecord.METHOD_MANUAL
            existing.marked_by = request.user.username
            existing.save(update_fields=["status", "method", "marked_by"])
        else:
            AttendanceRecord.objects.create(
                session=session,
                student=student,
                method=AttendanceRecord.METHOD_MANUAL,
                status=desired,
                marked_by=request.user.username,
                ip_address="faculty-console",
            )
        action = desired
    elif desired == "absent":
        if existing:
            existing.delete()
        action = "removed"
    elif existing:
        existing.delete()
        action = "removed"
    else:
        AttendanceRecord.objects.create(
            session=session,
            student=student,
            method=AttendanceRecord.METHOD_MANUAL,
            status=AttendanceRecord.STATUS_PRESENT,
            marked_by=request.user.username,
            ip_address="faculty-console",
        )
        action = "marked"

    after = session.present_count
    details = f"before={before} after={after}" + (f" reason={reason}" if reason else "")
    log_audit(request, f"record.{action}", f"{session.course.code}:{roll}", details)
    return JsonResponse({"ok": True, "action": action, "state": serialize_session_state(request, session)})


# ---------------------------------------------------------------------------
# Flagship Features: Leave/OD Queue, Audit Log, Notice Letter, Command Palette, PWA
# ---------------------------------------------------------------------------


@staff_required
def leaves_view(request):
    notice = ""
    error = ""
    if request.method == "POST":
        leave_id = request.POST.get("leave_id")
        decision = request.POST.get("decision")
        review_note = request.POST.get("review_note", "").strip()[:240]
        lr = get_object_or_404(
            LeaveRequest.objects.select_related("student", "session", "session__course"),
            id=leave_id,
        )
        # Ownership check for non-superusers
        if not request.user.is_superuser:
            allowed = (
                user_owns_session(request.user, lr.session)
                if lr.session
                else Course.objects.filter(
                    faculty=request.user,
                    branch=lr.student.s_branch,
                    year=lr.student.s_year,
                    section=lr.student.s_section,
                ).exists()
            )
            if not allowed:
                return custom_403(request, None)

        if decision == LeaveRequest.STATUS_REJECTED and not review_note:
            error = "Please enter a reason before rejecting this Leave / OD request."
        elif decision in (LeaveRequest.STATUS_APPROVED, LeaveRequest.STATUS_REJECTED):
            lr.status = decision
            lr.reviewed_by = request.user.username
            lr.review_note = review_note
            lr.reviewed_at = timezone.now()
            lr.save(update_fields=["status", "reviewed_by", "review_note", "reviewed_at"])
            # Automatically grant excused OD attendance if tied to a specific session
            if decision == LeaveRequest.STATUS_APPROVED and lr.session:
                AttendanceRecord.objects.update_or_create(
                    session=lr.session,
                    student=lr.student,
                    defaults={
                        "method": AttendanceRecord.METHOD_MANUAL,
                        "status": AttendanceRecord.STATUS_EXCUSED,
                        "marked_by": f"od:{request.user.username}",
                    },
                )
            detail = f"{lr.get_category_display()} — {lr.leave_date}"
            if review_note:
                detail += f" | Reason: {review_note}"
            log_audit(request, f"leave.{decision}", lr.student.s_roll, detail)
            notice = f"Marked {lr.student.s_roll} request as {decision}."

    status_filter = request.GET.get("status", "")
    base_qs = LeaveRequest.objects.select_related("student", "student__s_branch", "session", "session__course").all()
    if not request.user.is_superuser:
        owned_courses = Course.objects.filter(faculty=request.user)
        q_filter = Q(session__course__in=owned_courses)
        for c in owned_courses:
            q_filter |= Q(
                session__isnull=True,
                student__s_branch_id=c.branch_id,
                student__s_year_id=c.year_id,
                student__s_section_id=c.section_id,
            )
        base_qs = base_qs.filter(q_filter)
    qs = base_qs
    if status_filter in (LeaveRequest.STATUS_PENDING, LeaveRequest.STATUS_APPROVED, LeaveRequest.STATUS_REJECTED):
        qs = qs.filter(status=status_filter)

    return render(
        request,
        "FacultyView/leaves.html",
        {
            "active_nav": "leaves",
            "leave_rows": list(qs[:120]),
            "pending_count": base_qs.filter(status=LeaveRequest.STATUS_PENDING).count(),
            "approved_count": base_qs.filter(status=LeaveRequest.STATUS_APPROVED).count(),
            "rejected_count": base_qs.filter(status=LeaveRequest.STATUS_REJECTED).count(),
            "status_filter": status_filter,
            "notice": notice,
            "error": error,
        },
    )


@staff_required
def audit_log_view(request):
    action_filter = request.GET.get("action", "").strip()
    qs = AuditLog.objects.all()
    if action_filter:
        qs = qs.filter(action=action_filter)
    actions = list(AuditLog.objects.values_list("action", flat=True).distinct().order_by("action"))
    return render(
        request,
        "FacultyView/audit.html",
        {
            "active_nav": "audit",
            "logs": list(qs[:200]),
            "actions": actions,
            "action_filter": action_filter,
            "total_logs": AuditLog.objects.count(),
        },
    )


@staff_required
def student_notice_view(request, s_roll):
    student = get_object_or_404(
        Student.objects.select_related("s_branch", "s_year", "s_section"),
        s_roll=s_roll.upper(),
    )
    courses = Course.objects.filter(
        branch=student.s_branch, year=student.s_year, section=student.s_section
    ).order_by("code")
    subject_rows = []
    total_held = 0
    total_attended = 0
    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    for c in courses:
        held = AttendanceSession.objects.filter(course=c, is_deleted=False).count()
        rec_qs = AttendanceRecord.objects.filter(session__course=c, session__is_deleted=False, student=student).exclude(status=AttendanceRecord.STATUS_PENDING)
        if not c.excused_counts_as_present:
            rec_qs = rec_qs.exclude(status=AttendanceRecord.STATUS_EXCUSED)
        attended = rec_qs.count()
        plan = attendance_recovery_plan(attended, held, threshold)
        total_held += held
        total_attended += attended
        subject_rows.append({"course": c, "held": held, "attended": attended, **plan})

    overall = attendance_recovery_plan(total_attended, total_held, threshold)
    log_audit(request, "notice.view", student.s_roll, f"overall={overall['percentage']}%")
    return render(
        request,
        "FacultyView/shortage_notice.html",
        {
            "student": student,
            "subject_rows": subject_rows,
            "total_held": total_held,
            "total_attended": total_attended,
            "overall": overall,
            "generated_at": timezone.now().strftime("%d %B %Y"),
            "ref_code": f"SU-ATT-{timezone.now():%Y%m}-{student.s_roll[-3:]}",
        },
    )


@api_staff_required
@require_GET
def api_command_search(request):
    """Lightning-fast Ctrl+K command palette search across students, courses, and actions."""
    q = request.GET.get("q", "").strip()
    results = []

    actions = [
        {"type": "action", "title": "Live Attendance Console", "subtitle": "Go to /", "url": reverse("faculty_view")},
        {"type": "action", "title": "Retention Analytics & Heatmap", "subtitle": "Risk tiers, streaks & interventions", "url": reverse("analytics_view")},
        {"type": "action", "title": "Automated Alerts Queue", "subtitle": "Warning digests & parent messages", "url": reverse("alerts_view")},
        {"type": "action", "title": "History & Analytics", "subtitle": "Trends & past sessions", "url": reverse("history_view")},
        {"type": "action", "title": "Student Roster & Courses", "subtitle": "Manage 180 students & CSV import", "url": reverse("roster_view")},
        {"type": "action", "title": "Leave / OD Approvals", "subtitle": "Review student excusal requests", "url": reverse("leaves_view")},
        {"type": "action", "title": "Audit Activity Log", "subtitle": "Tamper-evident faculty actions", "url": reverse("audit_log_view")},
        {"type": "action", "title": "Export Shortage CSV (<75%)", "subtitle": "Download Excel-safe report", "url": reverse("export_shortage_csv")},
        {"type": "action", "title": "System Diagnostics & Security Posture", "subtitle": "Live stack, DB ping & DevOps checks", "url": reverse("system_status")},
        {"type": "action", "title": "In-Browser Camera QR Scanner", "subtitle": "Open /scan/ PWA scanner", "url": reverse("qr_scanner")},
    ]
    if request.user.is_superuser:
        actions.append({"type": "action", "title": "Faculty Approval Queue", "subtitle": "Approve pending faculty registrations", "url": reverse("faculty_approvals")})
    actions.append({"type": "action", "title": "Student Portal Hub", "subtitle": "Student registration & QR guide", "url": reverse("student_portal")})
    ql = q.lower()
    for a in actions:
        if not ql or ql in a["title"].lower() or ql in a["subtitle"].lower():
            results.append(a)

    if q:
        for st in Student.objects.filter(
            Q(s_roll__icontains=q) | Q(s_fname__icontains=q) | Q(s_lname__icontains=q)
        ).select_related("s_branch", "s_section")[:8]:
            results.append({
                "type": "student",
                "title": f"{st.s_roll} — {st.full_name}",
                "subtitle": f"{st.s_branch.code} Sec {st.s_section.section} • Print Shortage Notice",
                "url": reverse("student_notice", args=[st.s_roll]),
            })
        for c in Course.objects.filter(Q(code__icontains=q) | Q(name__icontains=q))[:5]:
            results.append({
                "type": "course",
                "title": f"{c.code} — {c.name}",
                "subtitle": f"{c.faculty_name} • Filter History",
                "url": f"{reverse('history_view')}?course={c.code}",
            })
    return JsonResponse({"results": results[:14]})


@require_GET
def pwa_manifest(request):
    manifest = {
        "name": f"{settings.INSTITUTION_NAME} — Real-Attend",
        "short_name": "Real-Attend",
        "description": "Smart anti-proxy QR attendance platform for Sharnbasva University.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0B2545",
        "theme_color": "#0B2545",
        "icons": [
            {
                "src": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 192 192'%3E%3Crect width='192' height='192' rx='40' fill='%230B2545'/%3E%3Cpath d='M96 26L34 52V96C34 137 62 170 96 178C130 170 158 137 158 96V52L96 26Z' fill='%23134074' stroke='%23DFA839' stroke-width='8'/%3E%3Crect x='70' y='70' width='22' height='22' rx='4' fill='%23DFA839'/%3E%3Crect x='100' y='70' width='22' height='22' rx='4' fill='%23FFF'/%3E%3Crect x='70' y='100' width='22' height='22' rx='4' fill='%23FFF'/%3E%3Crect x='100' y='100' width='22' height='22' rx='4' fill='%23DFA839'/%3E%3C/svg%3E",
                "sizes": "192x192",
                "type": "image/svg+xml",
            }
        ],
    }
    return HttpResponse(json.dumps(manifest), content_type="application/manifest+json")


@require_GET
def pwa_service_worker(request):
    sw = """
const CACHE = 'real-attend-v3';
const DYNAMIC_PREFIXES = ['/api/', '/checkin/', '/receipt/', '/admin/', '/login/', '/student-login/', '/my-attendance/', '/leave/', '/leaves/', '/audit/', '/projector/', '/sessions/', '/students/', '/history/', '/roster/', '/analytics/', '/alerts/', '/system/'];
self.addEventListener('install', () => {
  self.skipWaiting();
});
self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => clients.claim())
  );
});
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (DYNAMIC_PREFIXES.some((p) => url.pathname.startsWith(p)) || url.pathname === '/') {
    return; // Never cache dynamic or authenticated routes
  }
  if (url.pathname.startsWith('/static/')) {
    // Network-first so UI/CSS updates appear immediately; fall back to cache offline
    e.respondWith(
      fetch(e.request)
        .then((r) => {
          const copy = r.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
          return r;
        })
        .catch(() => caches.match(e.request))
    );
  }
});
""".strip()
    response = HttpResponse(sw, content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-store"
    return response


@staff_required
@require_GET
def api_backup_json(request):
    """Superuser-only full JSON snapshot export with optional PII redaction (?redact=1)."""
    if not request.user.is_superuser:
        return JsonResponse({"error": "Superuser access required for full backups."}, status=403)
    redact = request.GET.get("redact", "").lower() in ("1", "true", "yes")
    students = list(
        Student.objects.values(
            "s_roll", "s_fname", "s_lname", "email", "s_branch__code", "s_year__year", "s_section__section", "is_active"
        )
    )
    if redact:
        for st in students:
            st["email"] = "[REDACTED]"
    snapshot = {
        "institution": settings.INSTITUTION_NAME,
        "exported_at": timezone.now().isoformat(),
        "exported_by": request.user.username,
        "redacted": redact,
        "branches": list(Branch.objects.values("code", "name")),
        "courses": list(Course.objects.values("code", "name", "faculty_name", "branch__code", "year__year", "section__section", "credits", "excused_counts_as_present")),
        "students": students,
        "sessions": list(AttendanceSession.objects.values("id", "course__code", "room", "started_at", "expires_at", "ended_at", "is_active", "is_deleted", "created_by")),
        "records_count": AttendanceRecord.objects.count(),
    }
    log_audit(request, "backup.download", "database", f"redact={redact} students={len(students)}")
    response = HttpResponse(
        json.dumps(snapshot, indent=2, default=str),
        content_type="application/json; charset=utf-8",
    )
    response["Content-Disposition"] = f'attachment; filename="SU_RealAttend_Backup_{timezone.now():%Y%m%d_%H%M}.json"'
    response["Cache-Control"] = "no-store"
    return response


@api_staff_required
@require_POST
def api_bulk_action(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    before = session.present_count
    action = payload.get("action")
    reason = str(payload.get("reason", "")).strip()[:240]
    if action == "mark_all_present":
        existing_rolls = set(session.records.values_list("student_id", flat=True))
        to_create = [
            AttendanceRecord(
                session=session,
                student=st,
                method=AttendanceRecord.METHOD_MANUAL,
                status=AttendanceRecord.STATUS_PRESENT,
                marked_by=request.user.username,
            )
            for st in session.course.eligible_students()
            if st.s_roll not in existing_rolls
        ]
        AttendanceRecord.objects.bulk_create(to_create, ignore_conflicts=True)
    elif action == "clear_all":
        session.records.all().delete()
    elif action == "clear_flags":
        if not reason:
            return JsonResponse({"error": "A reason is required to resolve flags (flags are append-only)."}, status=400)
        # Preserve original flag_reason; record resolution metadata
        session.records.filter(is_flagged=True).update(
            flag_resolved_by=request.user.username,
            flag_resolution_reason=reason,
            flag_resolved_at=timezone.now(),
        )
    else:
        return JsonResponse({"error": "Unknown bulk action."}, status=400)

    log_audit(request, f"bulk.{action}", session.course.code, f"before={before} after={session.present_count} reason={reason}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@api_staff_required
@require_POST
def api_clone_session(request, session_id):
    """Clone a previous session's course, room, rotation, and GPS geofence in 1 click."""
    src = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, src):
        return JsonResponse({"error": "Forbidden."}, status=403)
    AttendanceSession.objects.filter(course=src.course, is_active=True, is_deleted=False).update(
        is_active=False, ended_at=timezone.now()
    )
    rot = src.rotate_interval_sec
    if not settings.DEBUG and rot == 0:
        rot = 20
    cloned = AttendanceSession.objects.create(
        course=src.course,
        room=src.room,
        expires_at=timezone.now() + timedelta(minutes=50),
        created_by=request.user.username,
        rotate_interval_sec=rot,
        require_pin=src.require_pin,
        pin_code=generate_pin(len(src.pin_code) if len(src.pin_code) in (4, 6) else 4),
        block_duplicate_device=src.block_duplicate_device,
        enable_geofence=src.enable_geofence,
        latitude=src.latitude,
        longitude=src.longitude,
        geofence_radius_m=src.geofence_radius_m,
        enforce_geofence=src.enforce_geofence,
        notes=src.notes,
    )
    log_audit(request, "session.clone", f"{cloned.course.code} ({cloned.room})", f"from={str(src.id)[:8]}")
    return JsonResponse({"ok": True, "state": serialize_session_state(request, cloned)})


def _compute_analytics_snapshot(user):
    """Shared retention analytics, heatmap, cohort benchmarks, and absence streaks."""
    sessions_qs = AttendanceSession.objects.select_related(
        "course", "course__branch", "course__year", "course__section"
    ).filter(is_deleted=False).order_by("-started_at")
    if not user.is_superuser:
        sessions_qs = sessions_qs.filter(course__faculty=user)
    sessions = list(sessions_qs)

    cohort_session_ids = defaultdict(list)
    for s in sessions:
        key = (s.course.branch_id, s.course.year_id, s.course.section_id)
        cohort_session_ids[key].append(s.id)

    students_qs = Student.objects.select_related("s_branch", "s_year", "s_section").filter(is_active=True)
    if not user.is_superuser:
        owned_cohorts = set(cohort_session_ids.keys())
        students = [
            st for st in students_qs if (st.s_branch_id, st.s_year_id, st.s_section_id) in owned_cohorts
        ]
    else:
        students = list(students_qs)

    # Confirmed records only (pending flagged excluded)
    attended_map = defaultdict(set)
    session_present_counts = defaultdict(int)
    flagged_records = []
    for r in AttendanceRecord.objects.filter(session__in=sessions).select_related("student", "session", "session__course"):
        if r.status != AttendanceRecord.STATUS_PENDING:
            attended_map[r.student_id].add(r.session_id)
            session_present_counts[r.session_id] += 1
        if r.is_flagged:
            flagged_records.append(r)

    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    buckets = {"healthy": 0, "watch": 0, "at_risk": 0, "critical": 0}
    student_insights = []
    for st in students:
        key = (st.s_branch_id, st.s_year_id, st.s_section_id)
        sids = cohort_session_ids.get(key, [])
        total_cls = len(sids)
        attended_set = attended_map.get(st.s_roll, set())
        attended_cnt = sum(1 for sid in sids if sid in attended_set)
        plan = attendance_recovery_plan(attended_cnt, total_cls, threshold)
        streak = calculate_absence_streak(sids, attended_set)
        tier = risk_tier(plan["percentage"], total_cls, streak)
        buckets[tier] += 1
        student_insights.append({
            "student": st,
            "attended": attended_cnt,
            "total_classes": total_cls,
            "percentage": plan["percentage"],
            "classes_needed": plan["classes_needed"],
            "safe_to_miss": plan["safe_to_miss"],
            "streak": streak,
            "tier": tier,
        })

    # Sort highest-risk students first
    tier_order = {"critical": 0, "at_risk": 1, "watch": 2, "healthy": 3}
    student_insights.sort(key=lambda x: (tier_order[x["tier"]], x["percentage"], -x["streak"]))

    # Day-of-week x Time-slot heatmap
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    slots = [("Morning (<11)", 0, 11), ("Midday (11-14)", 11, 14), ("Afternoon (14+)", 14, 24)]
    heat_totals = {(d, lbl): [0, 0] for d in range(6) for lbl, _, _ in slots}
    cohort_sizes = defaultdict(int)
    for st in students:
        cohort_sizes[(st.s_branch_id, st.s_year_id, st.s_section_id)] += 1

    for s in sessions:
        local_dt = timezone.localtime(s.started_at)
        wd = local_dt.weekday()
        if wd > 5:
            continue
        hr = local_dt.hour
        slot_lbl = next(lbl for lbl, lo, hi in slots if lo <= hr < hi)
        size = cohort_sizes.get((s.course.branch_id, s.course.year_id, s.course.section_id), 0)
        heat_totals[(wd, slot_lbl)][0] += session_present_counts[s.id]
        heat_totals[(wd, slot_lbl)][1] += size

    heatmap_rows = []
    for lbl, _, _ in slots:
        cells = []
        for wd in range(6):
            pres, tot = heat_totals[(wd, lbl)]
            pct = round((pres / tot) * 100, 1) if tot > 0 else None
            cells.append({"day": days[wd], "pct": pct, "present": pres, "total": tot})
        heatmap_rows.append({"slot": lbl, "cells": cells})

    # Section / Course benchmarks
    benchmarks = defaultdict(lambda: {"code": "", "name": "", "cohort": "", "sessions": 0, "present": 0, "eligible": 0})
    for s in sessions:
        b = benchmarks[s.course.code]
        b["code"] = s.course.code
        b["name"] = s.course.name
        b["cohort"] = f"{s.course.branch.code} {s.course.year.year}{s.course.section.section}"
        b["sessions"] += 1
        b["present"] += session_present_counts[s.id]
        b["eligible"] += cohort_sizes.get((s.course.branch_id, s.course.year_id, s.course.section_id), 0)

    benchmark_rows = []
    for b in benchmarks.values():
        b["pct"] = round((b["present"] / b["eligible"]) * 100, 1) if b["eligible"] else 0.0
        benchmark_rows.append(b)
    benchmark_rows.sort(key=lambda x: x["pct"])

    # Highest-risk anomaly feed
    anomalies = sorted(
        [
            {"record": r, "score": compute_anomaly_score(r)}
            for r in flagged_records
        ],
        key=lambda x: (-x["score"], -x["record"].marked_at.timestamp()),
    )[:12]

    return {
        "buckets": buckets,
        "student_insights": student_insights,
        "heatmap_days": days,
        "heatmap_rows": heatmap_rows,
        "benchmark_rows": benchmark_rows,
        "anomalies": anomalies,
        "total_students": len(students),
        "total_sessions": len(sessions),
    }


@staff_required
def analytics_view(request):
    notice = ""
    if request.method == "POST":
        roll = request.POST.get("s_roll", "").strip().upper()
        channel = request.POST.get("channel", "meeting")
        note = request.POST.get("note", "").strip()[:400]
        follow_up = request.POST.get("follow_up_date") or None
        student = Student.objects.filter(s_roll=roll).first()
        allowed = bool(student)
        if student and not request.user.is_superuser:
            allowed = Course.objects.filter(
                faculty=request.user,
                branch=student.s_branch,
                year=student.s_year,
                section=student.s_section,
            ).exists()
        if student and not allowed:
            return custom_403(request, None)
        if student and note:
            InterventionNote.objects.create(
                student=student,
                author=request.user,
                channel=channel,
                note=note,
                follow_up_date=follow_up,
            )
            log_audit(request, "intervention.add", roll, f"{channel}: {note[:80]}")
            notice = f"Intervention logged for {roll}."

    snap = _compute_analytics_snapshot(request.user)
    interventions_qs = InterventionNote.objects.select_related("student", "author")
    if not request.user.is_superuser:
        owned_rolls = [x["student"].s_roll for x in snap["student_insights"]]
        interventions_qs = interventions_qs.filter(student_id__in=owned_rolls)
    interventions = list(interventions_qs[:20])
    return render(
        request,
        "FacultyView/analytics.html",
        {
            "active_nav": "analytics",
            **snap,
            "at_risk_students": [x for x in snap["student_insights"] if x["tier"] in ("critical", "at_risk")][:40],
            "interventions": interventions,
            "channels": InterventionNote.CHANNEL_CHOICES,
            "notice": notice,
        },
    )


@staff_required
def alerts_view(request):
    from django.core.mail import send_mail

    notice = ""
    if request.method == "POST" and request.POST.get("action") == "send_email":
        roll = request.POST.get("s_roll", "").strip().upper()
        body = request.POST.get("message_body", "").strip()
        student = Student.objects.filter(s_roll=roll).first()
        if student and not request.user.is_superuser:
            if not Course.objects.filter(
                faculty=request.user,
                branch=student.s_branch,
                year=student.s_year,
                section=student.s_section,
            ).exists():
                return custom_403(request, None)
        if student and student.email and body:
            send_mail(
                subject=f"[{settings.INSTITUTION_NAME}] Attendance Warning — {student.s_roll}",
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[student.email],
                fail_silently=True,
            )
            InterventionNote.objects.create(
                student=student, author=request.user, channel="email", note="Automated attendance warning dispatched"
            )
            log_audit(request, "alert.email", student.s_roll, "Dispatched warning email")
            notice = f"Alert dispatched for {student.s_roll} ({student.email})."
        else:
            notice = "Could not dispatch email: student email or message body is missing."

    snap = _compute_analytics_snapshot(request.user)
    alerts = []
    for item in snap["student_insights"]:
        if item["tier"] in ("critical", "at_risk"):
            st = item["student"]
            msg = (
                f"Dear {st.full_name} ({st.s_roll}), your attendance at {settings.INSTITUTION_NAME} is "
                f"{item['percentage']}% ({item['attended']}/{item['total_classes']}). "
                f"You must attend the next {item['classes_needed']} consecutive class(es) to regain 75% eligibility."
            )
            if item["streak"] >= 3:
                msg += f" Note: {item['streak']} consecutive classes missed."
            alerts.append({**item, "message": msg})

    return render(
        request,
        "FacultyView/alerts.html",
        {
            "active_nav": "alerts",
            "alerts": alerts,
            "critical_count": sum(1 for a in alerts if a["tier"] == "critical"),
            "warning_count": sum(1 for a in alerts if a["tier"] == "at_risk"),
            "streak_count": sum(1 for a in alerts if a["streak"] >= 3),
            "smtp_configured": bool(settings.EMAIL_HOST),
            "notice": notice,
        },
    )


@staff_required
def system_status_view(request):
    """Live engineering diagnostics, security posture & Linux stack showcase (staff-only)."""
    import platform
    import sys
    import django

    t0 = time.perf_counter()
    student_count = Student.objects.filter(is_active=True).count()
    session_count = AttendanceSession.objects.filter(is_deleted=False).count()
    record_count = AttendanceRecord.objects.count()
    pending_count = AttendanceRecord.objects.filter(status=AttendanceRecord.STATUS_PENDING).count()
    db_ms = round((time.perf_counter() - t0) * 1000, 2)

    db_engine = settings.DATABASES["default"]["ENGINE"].rsplit(".", 1)[-1]
    cache_backend = settings.CACHES["default"]["BACKEND"].rsplit(".", 1)[-1]

    checks = [
        {"name": "Unique SECRET_KEY configured", "ok": "su-attendance-dev-key" not in settings.SECRET_KEY, "detail": "Env-injected cryptographic key"},
        {"name": "DEBUG disabled for production", "ok": not settings.DEBUG, "detail": f"DEBUG={settings.DEBUG}"},
        {"name": "X-Frame-Options clickjacking guard", "ok": settings.X_FRAME_OPTIONS == "DENY", "detail": settings.X_FRAME_OPTIONS},
        {"name": "HttpOnly session cookie", "ok": bool(settings.SESSION_COOKIE_HTTPONLY), "detail": f"SameSite={settings.SESSION_COOKIE_SAMESITE}"},
        {"name": "Secure cookie transport flags", "ok": bool(settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE), "detail": f"SESSION={settings.SESSION_COOKIE_SECURE}, CSRF={settings.CSRF_COOKIE_SECURE}"},
        {"name": "Shared cache backend active", "ok": cache_backend != "LocMemCache", "detail": cache_backend},
        {"name": "PIN brute-force lockout", "ok": settings.PIN_MAX_ATTEMPTS <= 5, "detail": f"{settings.PIN_MAX_ATTEMPTS} tries -> {settings.PIN_LOCKOUT_SECONDS}s"},
        {"name": "Stateless HMAC QR grace window", "ok": settings.QR_GRACE_SECONDS <= 15, "detail": f"{settings.QR_GRACE_SECONDS}s grace"},
        {"name": "GPS accuracy ceiling enforced", "ok": settings.GPS_MAX_ACCURACY_M <= 100, "detail": f"max ±{settings.GPS_MAX_ACCURACY_M}m"},
        {"name": "Immutable AuditLog active", "ok": True, "detail": f"{AuditLog.objects.count()} append-only events"},
    ]
    passed = sum(1 for c in checks if c["ok"])

    return render(
        request,
        "FacultyView/system_status.html",
        {
            "active_nav": "system",
            "python_ver": sys.version.split()[0],
            "django_ver": django.get_version(),
            "os_label": f"{platform.system()} {platform.release()}",
            "db_engine": db_engine,
            "db_ms": db_ms,
            "cache_backend": cache_backend,
            "student_count": student_count,
            "branch_count": Branch.objects.count(),
            "course_count": Course.objects.count(),
            "session_count": session_count,
            "record_count": record_count,
            "pending_count": pending_count,
            "intervention_count": InterventionNote.objects.count(),
            "leave_pending": LeaveRequest.objects.filter(status=LeaveRequest.STATUS_PENDING).count(),
            "audit_count": AuditLog.objects.count(),
            "checks": checks,
            "passed_checks": passed,
            "total_checks": len(checks),
            "score_pct": int(round((passed / len(checks)) * 100)),
            "trusted_proxies": settings.TRUSTED_PROXY_COUNT,
        },
    )


@api_staff_required
@require_GET
def api_export_csv(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    log_audit(request, "export.csv", session.course.code, f"present={session.present_count}")
    state = serialize_session_state(request, session)

    filename = f"SU_Attendance_{session.course.code}_{session.started_at:%Y%m%d_%H%M}.csv"
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")

    writer = csv.writer(response)
    writer.writerow([csv_safe(f"{settings.INSTITUTION_NAME}, {settings.INSTITUTION_LOCATION}")])
    writer.writerow(["Official Attendance Sheet"])
    writer.writerow([])
    writer.writerow(["Course Code", csv_safe(session.course.code), "Course Name", csv_safe(session.course.name)])
    writer.writerow(["Faculty", csv_safe(session.course.faculty_name), "Room", csv_safe(session.room)])
    writer.writerow(["Session Date", session.started_at.strftime("%d %b %Y, %H:%M"), "Status", "Active" if session.is_active else "Closed"])
    writer.writerow(["Present", state["present_count"], "Absent", state["absent_count"], "Attendance %", f"{state['percentage']}%"])
    writer.writerow([])
    writer.writerow(["USN", "Student Name", "Branch", "Year", "Section", "Status", "Marked At", "Method", "Marked By", "Proxy Flag", "Notes"])

    for row in state["roster"]:
        writer.writerow(
            [
                csv_safe(row["roll"]),
                csv_safe(row["name"]),
                csv_safe(row["branch"]),
                row["year"],
                csv_safe(row["section"]),
                row["status"].title(),
                row["marked_at"] or "-",
                (row["method"] or "-").upper(),
                csv_safe(row["marked_by"] or "-"),
                "FLAGGED" if row["is_flagged"] else "OK",
                csv_safe(row["flag_reason"]),
            ]
        )

    return response


@api_staff_required
@require_GET
def api_export_xlsx(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    log_audit(request, "export.xlsx", session.course.code, f"present={session.present_count}")
    state = serialize_session_state(request, session)
    data = build_session_xlsx_bytes(session, state)
    filename = f"SU_Attendance_{session.course.code}_{session.started_at:%Y%m%d_%H%M}.xlsx"
    response = HttpResponse(
        data,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


@api_staff_required
@require_GET
def api_export_pdf(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not user_owns_session(request.user, session):
        return JsonResponse({"error": "Forbidden."}, status=403)
    log_audit(request, "export.pdf", session.course.code, f"present={session.present_count}")
    state = serialize_session_state(request, session)
    data = build_session_pdf_bytes(session, state)
    filename = f"SU_Attendance_{session.course.code}_{session.started_at:%Y%m%d_%H%M}.pdf"
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


@staff_required
@require_GET
def export_shortage_xlsx(request):
    ctx = _build_roster_context(request)
    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    shortage_rows = [r for r in ctx["student_rows"] if r["is_shortage"]]
    data = build_shortage_xlsx_bytes(shortage_rows, threshold)
    log_audit(request, "export.shortage_xlsx", "roster", f"count={len(shortage_rows)}")
    response = HttpResponse(
        data,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="SU_Shortage_List_Below_{threshold}pct.xlsx"'
    response["Cache-Control"] = "no-store"
    return response


@staff_required
def schedule_view(request):
    """Academic terms, weekly timetable slots, and university holiday calendar."""
    from datetime import date, time as dt_time

    notice = ""
    error = ""
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "add_slot":
            course = Course.objects.filter(id=request.POST.get("course_id")).first()
            if not course or not user_owns_course(request.user, course):
                error = "You do not have permission to schedule this course."
            else:
                try:
                    dow = int(request.POST.get("day_of_week", "0"))
                    st = dt_time.fromisoformat(request.POST.get("start_time", "09:00"))
                    et = dt_time.fromisoformat(request.POST.get("end_time", "09:50"))
                    room = request.POST.get("room", "LH-204").strip()[:40] or "LH-204"
                    if et <= st:
                        error = "End time must be after start time."
                    else:
                        TimetableSlot.objects.create(
                            course=course, day_of_week=dow, start_time=st, end_time=et, room=room
                        )
                        log_audit(request, "timetable.add", course.code, f"dow={dow} {st:%H:%M}-{et:%H:%M}")
                        notice = f"Added timetable slot for {course.code}."
                except (ValueError, IntegrityError):
                    error = "Invalid time or duplicate timetable slot."
        elif action == "delete_slot":
            slot = TimetableSlot.objects.select_related("course").filter(id=request.POST.get("slot_id")).first()
            if slot and user_owns_course(request.user, slot.course):
                code = slot.course.code
                slot.delete()
                log_audit(request, "timetable.delete", code, "Removed slot")
                notice = "Timetable slot removed."
            else:
                error = "Slot not found or permission denied."
        elif action == "add_holiday" and request.user.is_superuser:
            try:
                h_date = date.fromisoformat(request.POST.get("date", ""))
                h_name = request.POST.get("name", "").strip()[:120]
                if not h_name:
                    error = "Holiday name is required."
                else:
                    Holiday.objects.update_or_create(
                        date=h_date,
                        defaults={"name": h_name, "term": AcademicTerm.objects.filter(is_current=True).first()},
                    )
                    log_audit(request, "holiday.add", str(h_date), h_name)
                    notice = f"Added holiday: {h_name}."
            except ValueError:
                error = "Enter a valid holiday date."
        elif action == "delete_holiday" and request.user.is_superuser:
            h = Holiday.objects.filter(id=request.POST.get("holiday_id")).first()
            if h:
                log_audit(request, "holiday.delete", str(h.date), h.name)
                h.delete()
                notice = "Holiday removed."
        elif action == "add_term" and request.user.is_superuser:
            try:
                code = request.POST.get("code", "").strip().upper()[:24]
                name = request.POST.get("name", "").strip()[:100]
                sd = date.fromisoformat(request.POST.get("start_date", ""))
                ed = date.fromisoformat(request.POST.get("end_date", ""))
                is_cur = request.POST.get("is_current") == "on"
                if not code or not name or ed <= sd:
                    error = "Enter valid term code, name, and date range."
                else:
                    AcademicTerm.objects.create(code=code, name=name, start_date=sd, end_date=ed, is_current=is_cur)
                    log_audit(request, "term.add", code, name)
                    notice = f"Saved academic term {code}."
            except (ValueError, IntegrityError):
                error = "Could not save academic term (code may already exist)."

    courses_qs = Course.objects.select_related("branch", "year", "section").all()
    slots_qs = TimetableSlot.objects.select_related("course").all()
    if not request.user.is_superuser:
        courses_qs = courses_qs.filter(faculty=request.user)
        slots_qs = slots_qs.filter(course__faculty=request.user)

    today = timezone.localdate()
    return render(
        request,
        "FacultyView/schedule.html",
        {
            "active_nav": "schedule",
            "courses": list(courses_qs),
            "slots": list(slots_qs),
            "holidays": list(Holiday.objects.all()),
            "terms": list(AcademicTerm.objects.all()),
            "current_term": AcademicTerm.objects.filter(is_current=True).first(),
            "today_holiday": Holiday.objects.filter(date=today).first(),
            "day_choices": TimetableSlot.DAY_CHOICES,
            "notice": notice,
            "error": error,
        },
    )
