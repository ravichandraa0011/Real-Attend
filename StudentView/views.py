from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from FacultyView.models import AttendanceRecord, AttendanceSession, Student
from FacultyView.utils import build_device_hash, get_client_ip


def _find_session_by_token(token: str):
    return (
        AttendanceSession.objects.select_related(
            "course", "course__branch", "course__year", "course__section"
        )
        .filter(Q(qr_token=token) | Q(previous_qr_token=token))
        .first()
    )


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

    students = list(session.course.eligible_students())
    marked_rolls = set(session.records.values_list("student_id", flat=True))
    error = ""

    if request.method == "POST":
        roll = request.POST.get("student_roll", "").strip().upper()
        entered_pin = request.POST.get("pin_code", "").strip()
        device_id = request.POST.get("device_id", "").strip()

        if not roll:
            error = "Please select your name and USN from the list."
        elif session.require_pin and entered_pin != session.pin_code:
            error = "Incorrect classroom PIN. Check the 4-digit PIN displayed on the projector."
        else:
            student = Student.objects.filter(s_roll=roll, is_active=True).first()
            if not student:
                error = "Selected student record was not found."
            else:
                existing = AttendanceRecord.objects.filter(session=session, student=student).first()
                if existing:
                    return redirect("student_receipt", record_id=existing.id)

                ip_addr = get_client_ip(request)
                device_hash = build_device_hash(request, device_id)

                dup_record = (
                    AttendanceRecord.objects.filter(session=session, device_hash=device_hash)
                    .exclude(student=student)
                    .first()
                )
                if dup_record and session.block_duplicate_device:
                    error = "This device has already been used to mark attendance in this session. Contact your faculty if you share a device."
                else:
                    is_flagged = dup_record is not None
                    flag_reason = (
                        f"Same device also marked {dup_record.student_id}"
                        if dup_record
                        else ""
                    )
                    # Mark as late if checked in more than 15 min after start
                    minutes_since_start = (timezone.now() - session.started_at).total_seconds() / 60
                    status = (
                        AttendanceRecord.STATUS_LATE
                        if minutes_since_start > 15
                        else AttendanceRecord.STATUS_PRESENT
                    )
                    record = AttendanceRecord.objects.create(
                        session=session,
                        student=student,
                        method=AttendanceRecord.METHOD_QR,
                        status=status,
                        ip_address=ip_addr,
                        device_hash=device_hash,
                        is_flagged=is_flagged,
                        flag_reason=flag_reason,
                    )
                    return redirect("student_receipt", record_id=record.id)

    return render(
        request,
        "StudentView/checkin.html",
        {
            "session": session,
            "students": students,
            "marked_rolls": marked_rolls,
            "error": error,
            "token": token,
        },
    )


def student_receipt(request, record_id: int):
    record = get_object_or_404(
        AttendanceRecord.objects.select_related(
            "student", "student__s_branch", "session", "session__course"
        ),
        id=record_id,
    )
    return render(
        request,
        "StudentView/receipt.html",
        {
            "record": record,
            "session": record.session,
            "student": record.student,
        },
    )


def add_manually_post(request):
    """Legacy POST endpoint redirected cleanly."""
    if request.method == "POST":
        active = AttendanceSession.objects.filter(is_active=True).first()
        if active:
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
