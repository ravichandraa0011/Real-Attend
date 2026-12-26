import csv
import json
from collections import defaultdict

from django.conf import settings
from django.db import IntegrityError
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import (
    AttendanceRecord,
    AttendanceSession,
    Branch,
    Course,
    Section,
    Student,
    Year,
    generate_pin,
)
from .utils import (
    build_checkin_url,
    generate_qr_png_bytes,
    serialize_session_state,
    sync_static_qr_file,
)


def _get_active_or_latest_session(session_id=None):
    if session_id:
        return get_object_or_404(
            AttendanceSession.objects.select_related(
                "course", "course__branch", "course__year", "course__section"
            ),
            id=session_id,
        )
    active = (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .filter(is_active=True)
        .first()
    )
    if active:
        return active
    return (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .order_by("-started_at")
        .first()
    )


def faculty_dashboard(request):
    session_param = request.GET.get("session")
    session = _get_active_or_latest_session(session_param) if session_param else _get_active_or_latest_session()
    courses = Course.objects.select_related("branch", "year", "section").all()
    recent_sessions = AttendanceSession.objects.select_related("course").order_by("-started_at")[:6]

    state = None
    if session:
        state = serialize_session_state(request, session)
        try:
            sync_static_qr_file(state["checkin_url"])
        except OSError:
            pass

    return render(
        request,
        "FacultyView/dashboard.html",
        {
            "active_nav": "dashboard",
            "session": session,
            "state_json": json.dumps(state) if state else "null",
            "state": state,
            "courses": courses,
            "recent_sessions": recent_sessions,
            "total_students": Student.objects.filter(is_active=True).count(),
            "total_sessions": AttendanceSession.objects.count(),
            "active_sessions_count": AttendanceSession.objects.filter(is_active=True).count(),
        },
    )


def projector_view(request, session_id):
    session = _get_active_or_latest_session(session_id)
    state = serialize_session_state(request, session)
    return render(
        request,
        "FacultyView/projector.html",
        {
            "session": session,
            "state": state,
            "state_json": json.dumps(state),
        },
    )


def history_view(request):
    sessions = list(
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .annotate(records_count=Count("records"))
        .order_by("-started_at")
    )

    session_rows = []
    trend_points = []
    total_pct_sum = 0.0
    total_flagged = 0

    for s in sessions:
        eligible = s.total_eligible
        pct = round((s.records_count / eligible) * 100, 1) if eligible else 0.0
        flagged = s.flagged_count
        total_flagged += flagged
        total_pct_sum += pct
        session_rows.append(
            {
                "session": s,
                "eligible": eligible,
                "present": s.records_count,
                "absent": max(0, eligible - s.records_count),
                "percentage": pct,
                "flagged": flagged,
            }
        )

    avg_rate = round(total_pct_sum / len(session_rows), 1) if session_rows else 0.0

    # Chronological order for chart (latest 10 sessions)
    for row in reversed(session_rows[:10]):
        s = row["session"]
        trend_points.append(
            {
                "label": f"{s.course.code}",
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
            "avg_rate": avg_rate,
            "total_sessions": len(session_rows),
            "total_flagged": total_flagged,
            "trend_json": json.dumps(trend_points),
        },
    )


def roster_view(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_student":
            roll = request.POST.get("s_roll", "").strip().upper()
            fname = request.POST.get("s_fname", "").strip()
            lname = request.POST.get("s_lname", "").strip()
            email = request.POST.get("email", "").strip()
            branch_id = request.POST.get("branch_id")
            year_id = request.POST.get("year_id")
            section_id = request.POST.get("section_id")

            if not (roll and fname and branch_id and year_id and section_id):
                return render(
                    request,
                    "FacultyView/roster.html",
                    _build_roster_context(request, error="Please fill all required student fields."),
                )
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
            except IntegrityError:
                return render(
                    request,
                    "FacultyView/roster.html",
                    _build_roster_context(request, error=f"A student with USN {roll} already exists."),
                )

        elif action == "delete_student":
            roll = request.POST.get("s_roll", "")
            Student.objects.filter(s_roll=roll).delete()
            return redirect(f"{reverse('roster_view')}?notice=Removed+{roll}")

        elif action == "add_course":
            code = request.POST.get("code", "").strip().upper()
            name = request.POST.get("name", "").strip()
            faculty_name = request.POST.get("faculty_name", "").strip() or "Faculty"
            branch_id = request.POST.get("branch_id")
            year_id = request.POST.get("year_id")
            section_id = request.POST.get("section_id")
            credits = request.POST.get("credits", "3")
            if code and name and branch_id and year_id and section_id:
                try:
                    Course.objects.create(
                        code=code,
                        name=name,
                        faculty_name=faculty_name,
                        branch_id=branch_id,
                        year_id=year_id,
                        section_id=section_id,
                        credits=int(credits),
                    )
                    return redirect(f"{reverse('roster_view')}?notice=Course+{code}+created")
                except (IntegrityError, ValueError):
                    return render(
                        request,
                        "FacultyView/roster.html",
                        _build_roster_context(request, error=f"Could not create course {code}."),
                    )

    return render(
        request,
        "FacultyView/roster.html",
        _build_roster_context(request, notice=request.GET.get("notice", "")),
    )


def _build_roster_context(request, error="", notice=""):
    branch_filter = request.GET.get("branch", "")
    year_filter = request.GET.get("year", "")

    students_qs = Student.objects.select_related("s_branch", "s_year", "s_section").filter(is_active=True)
    if branch_filter:
        students_qs = students_qs.filter(s_branch__code=branch_filter)
    if year_filter.isdigit():
        students_qs = students_qs.filter(s_year__year=int(year_filter))

    students = list(students_qs.order_by("s_roll"))

    # Compute real overall attendance % per student across sessions for their cohort
    sessions_by_cohort = defaultdict(int)
    for s in AttendanceSession.objects.select_related("course"):
        key = (s.course.branch_id, s.course.year_id, s.course.section_id)
        sessions_by_cohort[key] += 1

    attended_by_student = dict(
        AttendanceRecord.objects.values_list("student_id").annotate(c=Count("id"))
    )

    student_rows = []
    low_count = 0
    threshold = settings.ATTENDANCE_MIN_THRESHOLD
    for st in students:
        cohort_key = (st.s_branch_id, st.s_year_id, st.s_section_id)
        total_cls = sessions_by_cohort.get(cohort_key, 0)
        attended = attended_by_student.get(st.s_roll, 0)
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
        "low_count": low_count,
        "total_count": len(student_rows),
        "error": error,
        "notice": notice,
    }


def session_report_view(request, session_id):
    session = _get_active_or_latest_session(session_id)
    state = serialize_session_state(request, session)
    return render(
        request,
        "FacultyView/report.html",
        {
            "session": session,
            "state": state,
            "generated_at": timezone.now().strftime("%d %b %Y, %H:%M IST"),
        },
    )


def add_manually(request):
    """Legacy route: seamlessly redirect students to the active QR check-in page."""
    active = AttendanceSession.objects.filter(is_active=True).first()
    if active:
        return redirect("student_checkin", token=active.qr_token)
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
# JSON & Media API Endpoints
# ---------------------------------------------------------------------------


@require_POST
def api_start_session(request):
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else request.POST
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    course_id = payload.get("course_id")
    room = str(payload.get("room", "LH-101")).strip() or "LH-101"
    rotate_sec = int(payload.get("rotate_interval_sec", 20))
    require_pin = str(payload.get("require_pin", "true")).lower() in ("true", "1", "yes", "on")
    block_dup = str(payload.get("block_duplicate_device", "false")).lower() in ("true", "1", "yes", "on")
    notes = str(payload.get("notes", "")).strip()

    course = get_object_or_404(Course, id=course_id)

    # Optionally pause/end other active sessions for the same course
    AttendanceSession.objects.filter(course=course, is_active=True).update(
        is_active=False, ended_at=timezone.now()
    )

    session = AttendanceSession.objects.create(
        course=course,
        room=room,
        rotate_interval_sec=rotate_sec if rotate_sec in (0, 15, 20, 30, 60) else 20,
        require_pin=require_pin,
        pin_code=generate_pin(),
        block_duplicate_device=block_dup,
        notes=notes,
    )
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_GET
def api_session_state(request, session_id):
    session = _get_active_or_latest_session(session_id)
    return JsonResponse(serialize_session_state(request, session))


@require_GET
def api_session_qr(request, session_id):
    session = _get_active_or_latest_session(session_id)
    session.refresh_token_if_needed()
    url = build_checkin_url(request, session)
    png_bytes = generate_qr_png_bytes(url)
    response = HttpResponse(png_bytes, content_type="image/png")
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


@require_POST
def api_rotate_qr(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if not session.is_active:
        return JsonResponse({"error": "Session has already ended."}, status=400)
    session.refresh_token_if_needed(force=True)
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_POST
def api_end_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    if session.is_active:
        session.end_session()
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_POST
def api_reopen_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    session.is_active = True
    session.ended_at = None
    session.save(update_fields=["is_active", "ended_at"])
    session.refresh_token_if_needed(force=True)
    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_POST
def api_delete_session(request, session_id):
    session = _get_active_or_latest_session(session_id)
    session.delete()
    return JsonResponse({"ok": True})


@require_POST
def api_toggle_student(request, session_id):
    session = _get_active_or_latest_session(session_id)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    roll = str(payload.get("roll", "")).strip()
    student = get_object_or_404(Student, s_roll=roll)
    existing = AttendanceRecord.objects.filter(session=session, student=student).first()

    if existing:
        existing.delete()
        action = "removed"
    else:
        AttendanceRecord.objects.create(
            session=session,
            student=student,
            method=AttendanceRecord.METHOD_MANUAL,
            status=AttendanceRecord.STATUS_PRESENT,
            ip_address="faculty-console",
        )
        action = "marked"

    return JsonResponse({"ok": True, "action": action, "state": serialize_session_state(request, session)})


@require_POST
def api_bulk_action(request, session_id):
    session = _get_active_or_latest_session(session_id)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    action = payload.get("action")
    if action == "mark_all_present":
        existing_rolls = set(session.records.values_list("student_id", flat=True))
        to_create = [
            AttendanceRecord(
                session=session,
                student=st,
                method=AttendanceRecord.METHOD_MANUAL,
                status=AttendanceRecord.STATUS_PRESENT,
            )
            for st in session.course.eligible_students()
            if st.s_roll not in existing_rolls
        ]
        AttendanceRecord.objects.bulk_create(to_create, ignore_conflicts=True)
    elif action == "clear_all":
        session.records.all().delete()
    elif action == "clear_flags":
        session.records.filter(is_flagged=True).update(is_flagged=False, flag_reason="")
    else:
        return JsonResponse({"error": "Unknown bulk action."}, status=400)

    return JsonResponse({"ok": True, "state": serialize_session_state(request, session)})


@require_GET
def api_export_csv(request, session_id):
    session = _get_active_or_latest_session(session_id)
    state = serialize_session_state(request, session)

    filename = f"SU_Attendance_{session.course.code}_{session.started_at:%Y%m%d_%H%M}.csv"
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # UTF-8 BOM for clean Excel opening

    writer = csv.writer(response)
    writer.writerow([f"{settings.INSTITUTION_NAME}, {settings.INSTITUTION_LOCATION}"])
    writer.writerow(["Official Attendance Sheet"])
    writer.writerow([])
    writer.writerow(["Course Code", session.course.code, "Course Name", session.course.name])
    writer.writerow(["Faculty", session.course.faculty_name, "Room", session.room])
    writer.writerow(["Session Date", session.started_at.strftime("%d %b %Y, %H:%M"), "Status", "Active" if session.is_active else "Closed"])
    writer.writerow(["Present", state["present_count"], "Absent", state["absent_count"], "Attendance %", f"{state['percentage']}%"])
    writer.writerow([])
    writer.writerow(["USN", "Student Name", "Branch", "Year", "Section", "Status", "Marked At", "Method", "Proxy Flag", "Notes"])

    for row in state["roster"]:
        writer.writerow(
            [
                row["roll"],
                row["name"],
                row["branch"],
                row["year"],
                row["section"],
                row["status"].title(),
                row["marked_at"] or "-",
                (row["method"] or "-").upper(),
                "FLAGGED" if row["is_flagged"] else "OK",
                row["flag_reason"],
            ]
        )

    return response
